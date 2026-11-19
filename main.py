# =============================================================================
# 智能諸葛亮 AI 量化交易系統 — GCP Cloud Function (v12 rewrite)
# -----------------------------------------------------------------------------
# ⚠️ 2026-10-20 [R253]（使用者：「舊服務同 main.py 可以刪減不必要的 code」）：
#   舊 XAUUSD 引擎全部移除——電閘六關、錦囊 v4、加單、新聞鎖、AI 審核、送單、MT5 心跳／trade_result、
#   投資人日誌／關卡開關／送單參數／錦囊兩頁／控制台／重置頁（約 4,200 行）。黃金改由天覆陣獨立服務
#   zhuge-xau（xau/）負責；舊網址回 410 指去新服務。本服務而家只做富途／恒指／CME／各陣頁面同推送。
#   下面嘅變更紀錄保留作歷史；提到電閘、錦囊、送單嘅段落已經唔適用。舊程式見 git 歷史（R252 之前）。
# -----------------------------------------------------------------------------
# Rewrite of v11 that resolves logic-review findings R1–R67 (security still out
# of scope, as requested). Tags like [R4] mark where a finding is addressed.
#
# BEHAVIOUR CHANGES — read before deploying
#   * No dry-run mode: every approved signal is sent LIVE to the real account.
#   * Gate + trend state is ONE JSON document (regime, direction, armed,
#     hard lock, news lock) updated with GCS generation checks.      [R4 R9 R35]
#   * 2026-09-20 — 開閘依據改寫。三級共振第一次被量度（README §22/§23）：
#     修正 look-ahead 後 1~360 分鐘每個持倉長度的毛利 t 值都在 ±1.6 內，
#     延後一分鐘進場由 t=+5.28 掉到 −2.18，而 EA 每 60 秒才輪詢一次。
#     → 它退出開閘決策，只留在儀表板當雷達看。電閘改由五道風控關卡驅動：
#       市場時段 / 波動水位 / 空城計曝險上限 / 單日虧損 / 訓練節奏。
#       缺任何一項數據一律當成不過關（fail-closed）。   [R70 R72 R73]
#     GATE_DRIVER=REGIME 可一鍵回退成舊行為，只為了能並排比對。
#   * ⚠️ 但三級共振【沒有完全退場】：PureGCPPyramidingSession.evaluate_and_trigger
#     的第一行仍然讀 gate_state["dir"]，而那個 dir 是三級共振寫的。所以現在是：
#         armed（准不准下單）← 風控六關    ✅ 已量度
#         dir  （往哪個方向）← 三級共振    ❌ 未量度，且已證實無優勢
#     RANGE 時 dir = None，引擎直接 return None → 實際上 87.3% 的時間不會下單。
#     再加上 LONG_ONLY=1，等於「只在三級共振說 UP 的時候做多」。
#     → 進場規則本身仍然沒有任何回測支持。見 README §27。  [R77]
#   * LONG_ONLY 預設開啟：全期 1,464 筆中 671 筆空單每筆 −HK$0.84、
#     t = −0.25，八年半期望值為零，唯一作用是付點差。            [R71]
#   * 2026-09-20 — 進場引擎換成【錦囊 v4】（ENTRY_ENGINE=JINNANG）。   [R78]
#     舊的 PureGCPPyramidingSession 第一次被量度（README §28）：全期去掉最賺
#     5% → −HK$16,945、最大回撤 23.4%，而三級共振給的方向在配對檢驗下
#     t = +0.82（置換第 79.3 百分位）—— 不顯著。三級共振至此完全退場。
#     錦囊 v4：M15 區間突破 · 只做多 · ATR(14)÷價格 ≥ 0.10% · 抱 10 根 ·
#     無價格停損；出場由 EA 的 InpHoldMinutes = 150 分鐘定時全平。
#     TradingView 全期 513 筆（2018-03 → 2026-09）：年化 +2.47%、
#     最大回撤 5.72%。⚠️ 樣本外 −0.82%/年、異常值佔淨利 106% —— 未證實。
#     ENTRY_ENGINE=PYRAMID 可回退成舊引擎，只為了能並排比對。
#   * TARGET_HIT and manual LOCK are HARD locks that the state machine cannot
#     reopen. The dashboard "OPEN" button became "release hard lock / resume
#     auto"; the gate then reopens once the five risk checks pass.      [R10 R29]
#   * Position cap is risk-based: equity × RISK_PCT ÷ (SL distance × 100),
#     also capped by margin and HARD_MAX_LOTS.                              [R11]
#   * Entry rules are deterministic Python. The LLM is an optional reviewer
#     with ONE fail policy (AI_FAIL_OPEN, default = reject).        [R2 R5 R13 R14]
#   * Pyramid base price and pending SFT entries are written only after the
#     broker accepts the order.                                         [R3 R24f]
#   * News lock = ±30 min around High-impact USD events, from the FF JSON
#     feed (explicit UTC offsets). Unknown calendar blocks new entries.
#                                                                [R13e R16 R17]
#   * 2026-09-27 — [R94] action=futu_data 有了處理器：本地 Futu OpenD 推上來的
#     K 線與期權 IV 驗權杖後存進 futu/latest_snapshot.json，控制台顯示，
#     ?view=futu&format=json 可讀回。回 status "stored"，不再是 "ignored"。
#     只存、只顯示，不影響電閘與下單。
#   * 2026-09-27 — [R95] 外部來源按日封存：MT5 每根 M1、Futu 每次推送的 K 線與
#     期權 IV，存 archive/<source>/<instrument>/<日期>.json；?view=archive&format=json
#     &date=YYYY-MM-DD 讀回，給預設分支的每日彙整拉進 data/external/。
#     Futu 支援多代號（futu/snapshots/<代號>.json，?view=futu&format=json&symbol=）。
#   * 2026-09-27 — [R96] kline_type=K_DAY 的封包（本地腳本 v4 的每日日線抽樣，給數據
#     品質比對用）只按日封存，不覆蓋控制台與 ?view=futu 的即時快照。
#   * 2026-10-04 — [R97] 即月期貨（代號以 _FRONT 結尾，例 HK.HSI_FRONT）的「交易日 K」
#     （kline_type=K_SESSION，本地腳本 v7 合成：09:00 至翌日 09:00，日市＋當晚夜市算同一天）
#     按日封存並合併成一條序列 futu/daily/<代號>.json，不覆蓋即時快照；新頁面 ?view=futu_range
#     （&symbol=，預設 HK.HSI_FRONT）顯示過去一年每日波幅與最新 OHLC，&format=json 讀數據。
#     只存、只顯示，不影響下單。
#   * 2026-10-04 — [R98] 波幅頁加 HAR 波幅預測：當天預測與 80% 區間、逐日前推回測（誤差、區間命中率）、
#     圖上預測線；每個交易日第一包 K_SESSION 到達時把當天預測記到 futu/forecast/<代號>.json
#     （實時紀錄，事後對照）。只顯示，不影響下單。
#   * 2026-10-04 — [R99] 每個交易日四個時點：開市前預測當天波幅與高位／低位（ref ± 過去中位比例 × HAR 波幅），
#     12:00、16:30、03:00 檢討（由 5 分 K 封存按時間截取，排程晚到也不影響）。
#     ?view=futu_range&report=preopen|noon|close|night（&format=text）給 GitHub 排程發 Telegram；
#     檢討存 futu/reviews/<代號>.json；本地腳本送來的港股交易日曆存 futu/calendar/HK.json。只顯示，不影響下單。
#   * 2026-10-04 — [R100] 只有 5 分 K（或舊版沒標類型的封包）會更新即時快照；其他 K 線（日 K、交易日 K、
#     本地腳本 v9 匯出的 15／30／60 分 K 歷史）一律只按日封存，給「高低位是否已出現」的回測用。
#   * 2026-10-04 — [R101] 「今日／本週／本月的高位、低位已出現」三個策略（A 耗盡回落、B 機率法、C 時間點，
#     參數用回測最好那組）：每包即月期貨 5 分 K 到達時重算，任一策略第一次觸發就記到 futu/signals/<代號>.json，
#     ?view=futu_range&report=signals 給 GitHub 排程發 Telegram（&ack= 標記已發）；四次報告與波幅頁列出三個策略的現況。
#     回測見 research/hsi_futures_range/HIGH_LOW_IN_REPORT.md。只顯示，不影響下單。
#   * 2026-10-04 — [R102] 這套恒指即月期貨波幅系統在八陣登記為「風揚陣」（research/hsi_futures_range/FENGYANG.md）：
#     Telegram 訊息開頭加【風揚陣】，波幅頁標題與控制台連結加陣名。只改顯示文字。
#   * 2026-10-04 — [R103] 波幅頁改版給投資人看：今日／本週／本月三個區塊，各自顯示預測波幅（週、月 = 第一天
#     HAR × √交易日數 × 校準比例）、已走幾成、目前高低，以及 A／B／C 三個訊號的白話狀態；統計、明細表、說明收進下方。
#   * 2026-10-04 — [R104] 日／週／月過去每一次預測的誤差與命中率（逐日／逐段前推重算，日有實時紀錄就用紀錄）；
#     三張卡片各顯示過去 7 次預測與全部歷史的命中率，?view=futu_range&report=accuracy 給全部紀錄。
#   * 2026-10-04 — [R105] 今日／本週／本月卡片標題加日期（休市日今日卡改稱「下個交易日」）；每頁導覽列加「🌬️ 風揚陣波幅」。
#   * 2026-10-04 — [R106] 波幅頁加「💰 怎樣用來賺錢（四個方向）」：方向一比較恒指週期權價平 IV 與預測年化波幅、
#     方向二放盈虧回測結論（不賺錢，research/hsi_futures_range/MONEY_REPORT.md）、方向三四顯示今天的止蝕／倉位與波幅位置。
#   * 2026-10-04 — [R107] 方向一用 VHSI（HK.800125）合成回測：VHSI ÷ 預測 ≥ 1.2 時賣週期權有正回報（待真實報價校準）；
#     卡片即時顯示 VHSI ÷ 預測與是否達標（本地 FUTU_SYMBOLS 要加 HK.800125）。
#   * 2026-10-04 — [R108] 過去 7 次預測表加「預計範圍」；「80% 區間／命中」改成白話「預計範圍（十次有八次落在這裡）／落在範圍內」。
#   * 2026-10-04 — [R109] 今日卡的過去 7 次：改列預測高位／低位與預計範圍，高、低都落在範圍內才算 ✅（週、月照舊看波幅）。
#     另：方向二卡加一行「預先在預測高低位掛單、止蝕在範圍外」的回測結論（band_limit.py，每筆約 0）。
#   * 2026-10-04 — [R110] 方向二卡加「蛇蟠陣定方向＋預測位掛單」回測結論（snake_band.py，每筆 −12.5 點、RRR 0.90）。
#   * 2026-10-04 — [R111] 方向二卡加「跟蛇持倉多日＋週範圍止蝕」20 組回測結論（snake_week.py，附逐筆紀錄與獨立核對）。
#   * 2026-10-04 — [R112] 方向二卡加「日範圍止蝕」20 組回測結論（snake_week.py --stop day）。
#   * 2026-10-04 — [R113] 方向二卡加「預測高低位都出現後入・1:2 RRR」回測結論（hl_both.py）。
#   * 2026-10-04 — [R114] 方向二卡加訊號版（高位／低位已出現都亮後入・1:2 RRR）回測結論（hl_signal.py）。
#   * 2026-10-04 — [R115] 方向二卡加 R 測試結論（r_sweep.py，Futu＋HK50 差價合約）。
#   * 2026-10-04 — [R116] 📒 紙上交易：回測挑出的三條策略（🐍 蛇蟠陣、🅱️＋跟蛇＋3R、🅰️＋跟蛇＋2R）跟實時 5 分 K 走，
#     每包 K 線到達時記入市／出場，狀態與逐筆紀錄存 futu/paper/<代號>.json，通知經 report=signals 一起發 Telegram；
#     波幅頁加「📒 紙上交易」區，?view=futu_range&report=paper 給統計與逐筆；開市前預測多記九成日範圍邊（edge95）。
#     只是紙上紀錄，不接下單。
#   * 2026-10-04 — [R117] 方向一卡改用真實數據結論（港交所週／月期權結算價與 IV，research/hsi_futures_range/vrp_real.py）。只改顯示文字。
#   * 2026-10-04 — [R118] 📒 紙上交易加「波幅開閘」：今日 R̂ ÷ 過去 250 日 R̂ 中位 ≥ 1.2 就開閘，開閘日入市記 2 張、其餘 1 張，
#     固定 1 張與開閘雙倍兩條並記（research/hsi_futures_range/vol_gate.py：🅱️／🅰️ 的利潤集中在開閘日入市的交易，蛇沒有）。開市前預測多記
#     rhat_med250／gate_ratio／gate_open；預測、四次報告、入市通知與波幅頁都顯示今日開閘與否。
#   * 2026-10-05 — [R119] 預測高位／低位的「預計範圍」由 80%（10%／90% 分位）改為 96%（2%／98% 分位，HL_BAND_Q）：
#     逐日前推 558 天，高、低各自命中 96%、兩邊同時 92%（原本 80%／67%），平均範圍由 494 點擴到 849 點。
#     開市前紀錄多記 band_q；舊紀錄（80% 範圍）在準繩統計裡改用逐日前推重算，令全部歷史同一口徑。全日波幅的預計範圍不變（80%）。
#   * 2026-10-12 — [R165] 📈 HTF 每日掛單頁（?view=htf，&format=json）：讀鳥翔分支 analysis/htf_daily/（HTF_RAW_BASE 可改）港台日美四市場嘅
#     明日掛單、持倉、前向已平倉、參數，快取 30 分鐘、GCS htf/ 後備；策略總表加 htf_<市場> 四行；🖨️ 列印（表頭每頁重印）。只讀、唔重算、唔落單。
#   * 2026-10-12 — [R164] 導覽「⚔️ 八陣圖指令台」改名「🐍 蛇蟠陣」（頁面 ?view=bazhentu 不變）。
#   * 2026-10-12 — [R162] 🧭 策略總表（?view=strategies）加「🖨️ 列印成 PDF」按鈕（PRINT_CSS／print_toolbar_html）；自動重載由 meta refresh 改 JS（列印中唔重載）。
#   * 2026-10-12 — [R160] 🐤 金絲雀頁（?view=canary，&format=json）：只顯示金絲雀工作流產出（預設分支 canary/ 四個檔，CANARY_RAW_BASE 可改），
#     記憶體快取 30 分鐘、GCS canary/ 後備；頂部日期卡、三軸、黃鳥、試用層／W1（無警報權）、最近 30 日表、T−1 回驗原文、發送紀錄、全文；
#     過香港 07:30 仍未更新就黃字提示。唔重算燈色、唔入電閘、唔影響下單。
#   * 2026-10-12 — [R159] ☁️ 雲垂陣頁（?view=yunchui）：公開 JSON＋富途即時 Δ 預算、持倉卡、事件、更正紀錄；同日：風揚陣導覽改名
#     「風揚陣恆指波幅」「風揚陣ES 波幅」、ES／NQ 頁配色同恒指分開（FY_THEMES）、R157 風揚陣／地載陣頁「列印成 PDF」（PRINT_CSS）、
#     R153–R156 見 tradingview/RISK_HANDOFF_20261010.md。
#   * 2026-10-11 — [R152] 📊 基金報告（?view=fund_report，&format=json）：本地 gcp_ib/futu_pnl_export.py 推富途成交、手續費、
#     資金流水、持倉（action=futu_pnl → futu/pnl/latest.json）；按合約先入先出計已實現盈虧，由 2026-09-01 起按產品分月／季／年，
#     列毛利、手續費、淨額（美元按 FUTU_USD_HKD 折港幣，預設 7.8）；期權到期冇平倉成交而又唔喺現有持倉，當到期歸零並標明待核對。
#     資金流水（含入／出金）預設唔公開（FUND_REPORT_SHOW_FLOWS=1 先顯示），原始數據留喺私人 bucket 對數。只顯示，唔影響下單。
#   * 2026-10-17 — [R207] 基金報告加未實現盈虧（futu/risk/latest.json 每個持倉富途 pl_val，美元折港幣，按產品）、總盈虧，
#     同每月／每季／每年績效表（已實現淨額、未實現只計入現時期間、總盈虧、回報率、平倉筆數、勝率）。回報率本金
#     FUND_REPORT_CAPITAL_HKD，冇設就用富途期貨戶口現時權益（近似）；權益絕對值唔顯示、唔入 JSON。只顯示，唔影響下單。
#   * 2026-10-17 — [R214] 基金報告加「詳細統計」：總盈虧、手續費、最大單筆賺／蝕、平均持倉時間（賺／蝕）、Profit factor、
#     RRR（平均賺 ÷ 平均蝕）、Sharpe（工作日淨盈虧年化 √252，rf＝0）、交易日／賺蝕日、平均及最佳／最差一日。只顯示。
#   * 2026-10-14 — [R181] 方向一開倉門檻（緩衝）由 HK$260,000 改 HK$150,000（使用者折衷；RISK_LADDER 緩衝線 ×0.25 之後）。
#   * 2026-10-14 — [R180] 方向一補做：上週五因風控閘冇開倉、到期週頭兩個交易日緩衝回升 → 操作箱顯示沽本週到期 1σ（至少剩 3 日），
#     權利金閘 80 × √(剩餘交易日 ÷ 5)（剩 4 日 72、剩 3 日 62 點）。依據 research/hsi_futures_range/iv_timing/（使用者 10-14 同意）。
#   * 2026-10-14 — [R179] 方向一權利金門檻由 60 點改 80 點（使用者「安全一點」；iv_decide：合成權利金 < 80 點每週 −45、t −3.8）。
#   * 2026-10-14 — [R178] 期權 IV：讀 futu/iv_push.py 推上嚟嘅 HK.HSI_IV／US.ES_IV（SPX）／US.NQ_IV（NDX）快照，
#     三頁方向一操作箱加「📈 期權價平 IV」表（本週／下週／月尾、÷ 預測、到期 1σ），σ點改用同到期日嘅真實 IV（冇先用舊來源／預測）；
#     美股頁唔再誤用恒指期權 IV。
#   * 2026-10-14 — [R177] 方向一操作箱（恒指／ES／NQ）加「🎲 按同一套數據」：週內碰到 Put／Call 行使價的機率、到期收在兩腳之間的機率、
#     平均賠付點數（十次有一次的賠付）；1σ 與變體兩組。用週卡同一份校準（過去各週高／低／收 ÷ R̂×√n），以現價為參考。
#   * 2026-10-14 — [R176] 波幅頁（恒指／ES／NQ）預測卡加「🎲 價位機率表」：昨收上下各 4 級價位（級距 ≈ R̂ ÷ 4 取整）
#     今日／本週內／本月內被碰到的機率（過去（高−昨收）÷R̂、（昨收−低）÷R̂ 分佈換算，已碰到標 ✅）；收市高過昨收的機率與
#     收市八成範圍；日卡另加「📊 對比」：預測對昨日、5 日、22 日平均實際波幅。只係統計估計，唔係期權隱含機率。
#   * 2026-10-13 — [R174] 📊 基金報告頁加「🗓 週報／📘 月報」：GitHub 排程 ops_reports.yml（週日 09:00、每月 1 日 09:30 HKT）
#     寫 GCS ops/reports/public.json（公開版，不含權益絕對值，各留 12 份）；本頁讀取顯示最新一份＋舊份摺疊，&format=json 多 "reports"。
#     完整版（含權益）只發 Telegram、存 ops/reports/<kind>/。讀唔到就唔顯示，唔影響原有已實現盈虧表、唔影響下單。
#   * 2026-10-13 — [R172] 每日成交紀錄：action=futu_pnl 收到成交後，另計當日逐筆成交、按合約彙總、FIFO 平倉（點數、幣值），
#     存 futu/deals/<香港日期>.json（今日＋前一日，夜盤跨日）。總指揮 16:45／03:15 讀嚟入收市摘要同通報雲垂。本機 auto_risk 加 03:05／16:35 匯出時段。
#   * 2026-11-15 — [R374] 🗂️ action=futu_research_upload：富途數據 VM 用 webhook 權杖上載研究數據到 GCS futu/research/（只准文字檔、可分段；唔改 IAM）。
#   * 2026-11-19 — [R389] 📝 分析頁計分卡搬去最底（使用者「計分卡喺最底」）；✍️ ?view=posts 每日九篇 PDF（ES／NQ／恒指 × 盤前／盤中／盤後，scripts/analyst_post_pdf.py 上載 ops/longfei/analyst/posts/）。
#   * 2026-11-17 — [R386] ✍️ action=breadth_push：TradingView Pine Script 警報推 MMTW／S5TW／SPX／RSP（要權杖），按日存 GCS ops/longfei/analyst/breadth/mmtw/history.json＋latest.json（分析專欄寬度週報用）。
#   * 2026-11-17 — [R385] 人手守則刪「4 小時至 1 日最好」（樣本外冇重現，#11086）；FUTU_TEAM_RULES_SINCE＋futu_team_on 按日分簿（使用者「加生效日」）。
#   * 2026-11-19 — [R392] 龍飛陣分析頁：每日九篇（最近 7 日，撳入去開 PDF）放最頂，之前嘅每日分析摺埋擺之後，計分卡最底（使用者 11-19）。
#   * 2026-11-19 — [R391] 龍飛陣分析頁唔再列每日合併分析文章（使用者 11-19「有每日9篇，呢個唔要」），改連去每日九篇；計分卡保留。
#   * 2026-11-19 — [R390] 分析欄三頁（龍飛陣分析、龍飛分析原文、每日九篇）唔用「使用者」字眼，改「龍飛」（使用者 11-19 經分析欄轉）。
#   * 2026-11-18 — [R388] 公開網頁唔提 AI／Claude（使用者 11-18「免攻擊」）：龍飛陣即日回測標題同說明改字；html_page 輸出前 public_scrub 換走指我哋系統用 AI／Claude 嘅字眼；首頁 hub 字樣去 AI。
#   * 2026-11-18 — [R387] 📝 龍飛陣分析頁：計分卡同每篇分析格都包捲動框（最高 520px）（使用者 11-18）。
#   * 2026-11-18 — [R386] 📊 基金報告：週報／月報由最頂移去最底，每份加捲軸（最高 420px）（使用者 11-18）。
#   * 2026-11-17 — [R384] 📜 守真心法：山崎→山路崎嶇、手民之誤→手誤；前言、鐵律篇、第 1–5 節同後記逐條補典故／出處。
#   * 2026-11-17 — [R383] 📜 守真心法錯別字：後掖→後學、安車→安居平五路、彎徑→彎路、有緻→有致、蘿底→籮底、穩打穩紮→穩紮穩打、信命→使命、浮沉→沉浮、風高→風吹草低等。
#   * 2026-11-17 — [R382] 📜 守真心法：芻稿→初稿、目錄改無編號清單（唔再同章節號重疊）、4.1「天亦往往不從人願」→「造物往往弄人」＋出處、加 6.18／6.19、6.1 出處改毛澤東。
#   * 2026-11-15 — [R373] 📜 守真心法：缸湖→江湖、6.4 刪「甲」、6.3 巍然→巋然；段落左右對齊。
#   * 2026-11-15 — [R372] 📜 守真心法：頂部加目錄、雋語心法 6.1–6.17 逐條加出處、修正日式異體字／錯別字（靱→韌、予測→預測、着→著、嬴→贏等）。
#   * 2026-11-15 — [R371] 📜 守真心法頁尾加「🌟 後記：千萬之夢」（使用者原文轉繁體）。
#   * 2026-11-15 — [R370] 📜 守真心法頁轉繁體＋每節每條加 emoji（?view=rules&v=2）。
#   * 2026-11-15 — [R369] 📏 人手交易守則頁加版本分頁：第二版＝使用者守真《缸湖心法》（?view=rules&v=2，原文照錄）。
#   * 2026-11-13 — [R368] 🔮 奇門遁甲陣頁（?view=qimen 記錄簿、?view=qimen_kb 知識庫）：唯讀，原樣供應 GCS qimen/web/ 底下
#     兩個固定 HTML（奇門遁甲陣用 gcp_agent.py put 更新，唔使再部署）；全部紙上，唔讀唔寫任何交易狀態。使用者 11-13「放上 tnt-hk.com」。
#   * 2026-11-12 — [R367] 🐍 蛇蟠陣頁（?view=bazhentu）加黃金：MGC 微型金期貨（用 levels.mgc.fut 期貨口徑）、黃金 ETF（只做多，levels.mgc 現貨口徑）。
#     使用者 11-12（總指揮轉述）「改用我哋自己嘅網頁」：claude artifact 指令台每次寫入都要人批，改用本服務；通道數據照舊由蛇蟠陣分支 levels.json 自動轉發，
#     每日 Routine 唔使再寫網頁。騰訊即時價只套用恒指，黃金用 levels.json 延遲價。
#   * 2026-11-07 — [R366] 風揚陣：策略總表「💼 富途實倉」唔再顯示已過到期日嘅期權殘留（HK.HSI／HK.MHI／US 個股期權，代碼有 YYMMDD）；
#     富途 API 到期後仲列住舊週權。到期日當日照顯示；只改顯示，唔影響 auto_risk 同下單。
#   * 2026-10-31 — [R365] 🐤 金絲雀頁加「👀 留神清單（W2）」：讀 canary/watch_status.json（PR #520），只顯示、無警報權、唔改燈色。
#   * 2026-10-31 — [R364] 總指揮：FUTU_TEAM_RULES 加虎翼（美股個股期權 US.XXXXyymmdd[CP]strike → 🐯 虎翼）、NQ 期貨歸人手；
#     人手卡止損欄刪咗已平嘅 EW P7750。只改配對顯示，唔影響下單。
#   * 2026-10-11 — [R151] 總指揮：富途實倉按陣配對。futu/risk/latest.json 嘅持倉按 FUTU_TEAM_RULES 歸入雲垂陣、風揚陣・方向一、
#     使用者人手；配對唔到嘅入「未配對」。策略總表（?view=strategies）加「💼 富途實倉（按陣）」一節公開持倉、盈虧、止損用量同
#     警報（使用者同意投資人睇；唔顯示戶口權益、保證金金額）。Telegram 警報前面標陣名；出現新嘅未配對持倉即時發 Telegram。
#     富途風險／總指揮 Telegram 改用 @HC_HK_Signal_bot（TG_HK_BOT_TOKEN／TG_HK_CHAT_ID）；地載陣照用 TG_BOT_TOKEN（@HC_Gold_Signal_bot）。
#   * 2026-10-11 — [R150] action=scan_push：本地 futu/scan_push.py 前向測試（恒指牛熊證折讓、恒指窩輪 vs 期權 IV、界內證）
#     每輪把掃描列與摘要推上來，按 kind 存 futu/scan/<kind>/latest.json、runs/<日期>/<時分>.json、history/<日期>.json（摘要）。
#     ?view=scan&kind=cbbc|warrant|inline&format=json 讀最新（&date= 讀某日摘要）。只存、不影響下單。
#   * 2026-10-11 — [R149] action=futu_risk 代發 Telegram：同上一份 futu/risk/latest.json 比較，警報出現、升級（⚠→⛔）或解除先發
#     （用 R142 tg_send，權杖只喺 Cloud Run）；本地腳本自己發過（client_telegram=true）就唔重複。只通知，唔影響下單。
#     另加富途期貨戶口保證金緩衝警報（權益 − 維持保證金）：< 6 萬即時通知、< 2 萬升級「危急」（可能被追繳／強平），
#     同一級每再跌 1 萬先再發，回到 8 萬以上先解除（門檻可用環境變數 FUTU_MARGIN_WARN／_CRIT／_CLEAR／_STEP 改）。
#     狀態存 futu/risk/margin_alert.json。通知列權益、維持保證金、緩衝、MHI 淨手數、蝕光緩衝要恒指／ES 郁幾多。
#   * 2026-10-11 — [R148] action=inline_scan：本地 futu/inline_push.py 定時掃描恒指界內證對恒指期權的公平價
#     （research/warrants_cbbc/inline_vs_options.py --live 的結果：每隻買賣價、公平價區間、相對中值溢價、鎖定套利淨額、
#     自做 condor 成本）→ 驗權杖後存 futu/inline/latest.json、每次全文 futu/inline/runs/<日期>/<時分>.json、
#     按日摘要 futu/inline/history/<日期>.json。?view=inline&format=json 讀最新（&date= 讀某日摘要）。只存、不影響下單。
#   * 2026-10-11 — [R147] action=futu_risk：本地 gcp_ib/auto_risk.py 定時推富途持倉風險（權益、保證金緩衝、止損用量、雲垂 Δ、
#     警報、報告全文）→ 驗權杖後存 futu/risk/latest.json，逐次指標按日記 futu/risk/history/<日期>.json。
#     持倉屬私人資料：唔放 archive/（?view=archive 公開讀得到），亦冇任何 GET 頁面；只可以用服務帳戶讀
#     （scripts/gcp_agent.py cat --object futu/risk/latest.json）。只存，唔進電閘、唔影響任何下單。
#   * 2026-10-10 — [R146] 落單格式 Telegram：突破V、穩60、進NQ 加通知；五個成份（衡、缺、突破V、穩60、進NQ）的開倉／加倉／
#     平倉通知改成落單格式——方向、張數（穩60 已乘地載・合的 2 份）、市價或掛單價、止賺限價、止蝕止損、下次加倉價與張數、
#     改單提示、所屬組合。穩60／進NQ 的通知存地載陣狀態檔（id dz:），突破V 存 dizai/tupo/（id tupo:）。
#   * 2026-10-10 — [R145] 🧩 地載・合（整體組合）前向測試，分「不含衡」（缺×1＋突破V×1＋穩60×2＋進NQ×1）與「含衡」（再加衡×1）
#     兩個版本並排比較（research/hsi_futures_range/portfolio.py）。新成份：地載・穩60（60 分 RSI，DIZAI_VARIANTS）、
#     突破V（開市突破 ±0.25%、上日 VHSI > 一年 75 分位、1R 止賺、收市平倉，dizai/tupo/；VHSI 歷史 = repo 每日更新的
#     canary/data_external/vhsi_daily.csv ＋ GCS 富途 5 分 K 封存補最近幾日）。合併盈虧按平倉日計；策略總表加突破V、合的淨倉。
#     突破V、穩60、合不發 Telegram（缺、衡照舊）。
#   * 2026-10-10 — [R144] 🧭 策略總表（?view=strategies，&format=json）：真錢（錦囊 v4 黃金、蛇蟠陣大恒指人手）與紙上
#     （風揚陣三條、地載陣四組、地載・衡、地載・缺）共 7 類策略一表，即時讀各自狀態檔列出現時持倉方向；同一商品
#     有好有淡就標「方向相反」，提醒同一戶口會對銷。蛇蟠陣實倉只在使用者瀏覽器（指令台），這裏列蛇蟠陣訊號方向。
#   * 2026-10-10 — [R143] 地載・缺（開市跳空突破）前向測試：日市 09:15 開市相對上日收市跳空 ≥ 0.5%、Nasdaq 隔夜（上日日市收市 →
#     今日開市）有數據時，等先升／跌 0.25% 那邊突破；突破方向要跟 Nasdaq 隔夜相反、入場前一根 RSI 不在極端（買 < 70／沽 > 30）
#     才入場 1 張；止蝕在對面（0.5%），日市收市平倉。每日最多一筆。獨立狀態檔 dizai/que/，跟研究 open_breakout.simulate 逐筆一致；
#     地載陣頁面加一節；Telegram 通知（今日條件、入場、止蝕、收市平倉）與地載・衡同一套（【地載陣・缺】）。
#   * 2026-10-10 — [R142] 地載・衡 Telegram 通知：開閘提醒（當日升／跌到開閘線，每日每方向一次）、開倉、加倉、止賺、災難止蝕。
#     通知記在 dizai/heng/ 狀態檔；Cloud Run 有 TG_BOT_TOKEN／TG_CHAT_ID 就在推進後直接發（約 1–2 分鐘），
#     沒有就經 ?view=futu_range&report=signals 由 GitHub 排程 hsi-peak-signal 代發（約 15 分鐘）。落後最新 K 線超過
#     DIZAI_HENG_STALE_MIN 分鐘的通知（例如斷線後補算）不發，只記錄。
#   * 2026-10-10 — [R141] 地載・衡（滾動選參、災難止蝕 2%）前向測試：每年 1 月只用前兩年數據、由 1,280 組參數選「盈虧 ÷ 最深浮虧」
#     最高的一組用一整年（DIZAI_HENG_PICKS；research/hsi_futures_range/regime2.py --select YEAR）。RSI 上下限／穿越轉向／升跌開閘／
#     止賺 %／加倉／災難止蝕都跟當年參數走；持倉沿用開倉時的參數。獨立狀態檔 dizai/heng/，跟研究 rsi_basic.run_adds 逐筆一致；
#     地載陣頁面最上方新增一節（今年參數、今日開閘線、持倉、前向統計、2021–2026 滾動測試逐年成績）。
#   * 2026-10-10 — [R140] 地載陣加兩組跨市場篩選：地載・穩＋Nasdaq、地載・進＋Nasdaq（止蝕 1,500）——訊號出現時，Nasdaq（MT5 推送的
#     NAS100 5 分 K，US.NQ_FRONT）同一段時間（恒指上一個交易日最後一根 → 訊號那根）有同方向走就不逆市；沒有數據照做。頁面四組並列，
#     列出現在 Nasdaq 升跌與今天沽／買會否被擋（research/hsi_futures_range/dizai_cross.py）。
#   * 2026-10-10 — [R139] 地載・進加「期權保護（紙上）」：加到 2 張時買同數量價外 1 × ATR20、14 日的 Call（沽單）／Put（好單），
#     平倉時賣回；Black-Scholes＋Futu 推送的 VHSI 估價，買賣各扣 max(2 點, 5%)。頁面列預備／已買的期權、期權盈虧、連期權的前向統計，
#     兩組的八年 Sharpe 與最大回撤（research/hsi_futures_range/dizai_options.py）。
#   * 2026-10-10 — [R138] ⛰️ 地載陣改為「升跌 ≥ 2% 逆市＋加倍攤平（1→2→4 張）＋留倉」兩組前向測試：地載・穩（RSI 轉向、間距 0.75 × ATR20、
#     止賺 30、止蝕 1000）與地載・進（RSI 穿越、間距 1 × ATR20、止賺 150、止蝕 3000、過去 5 日同向 ≥ 3% 不做）。逐根推進 1 分 K（最新一根下一包才算），
#     RSI 與持倉狀態存 dizai/forward/（version 2）；頁面列今日開閘線、持倉加倉／止賺／止蝕價、前向勝率與 RRR、八年回測與安全邊際。
#   * 2026-10-09 — [R137] ⛰️ 地載陣（?view=dizai，公開；&format=json）：恒指即月期貨 1 分 K「RSI 逆市＋加倉攤平」前向測試與今日策略。
#     規則＝research/hsi_futures_range/rsi_avg_down.py 收市平倉版（當日升跌 ≥ 1% 時 RSI(14) 穿 80／20 逆市、止賺看入場時當日極值、
#     平均成本 2% 止蝕、逆向 300 點加倉、回平均成本減到 1 張、03:00 全平）。本地腳本 v14 每 5 分鐘推 K_1M → 重算當天，存 dizai/forward/。
#   * 2026-10-09 — [R136] 操作箱的狀態分三種：操作日 16:30 前「今天就是操作日」、16:30 後到下週第一個交易日開市前「操作時段：現在可以沽」、
#     其後「下次操作：下週五」；每種都寫明今天的日期。八陣圖指令台「目前實倉」改為 多／空／空手 ＋ 張數（手機鍵盤打不到負號）。
#   * 2026-10-09 — [R135] 波幅頁加「📘 方向一實際操作」橫向箱（_fy_howto）：下次操作日、六個步驟配今天的數字（遠期價、價平 IV、σ點、
#     建議行使價、到期日、權利金門檻）、資金與變體；恒指用 Futu 週期權 IV（沒有就用風揚陣預測），ES 標明未回測。
#     頁頂「⏱️ x 分鐘前更新」改為「⏱️ 10-09（五）14:35 更新（2 分鐘前）」。
#   * 2026-10-09 — [R134] ES 頁加「💰 怎樣用來賺錢（四個方向）」：方向二用 ES 8 年 15 分 K 回測（research/us_futures/fade_us.py：反向做不賺，
#     同恒指）；方向一（ES 期權／VIX）未回測、沒有 VIX 餵價，只列出做法；方向三、四用 ES 的預測與單位（每點 US$50，MES US$5）。
#     恒指頁方向一加「每週沽 1σ 勒式」實際規則的連結（research/hsi_futures_range/STRANGLE_1SIGMA.md）。
#   * 2026-10-08 — [R133] ES 的四次 Telegram 報告（.github/workflows/es_range_report.yml，紐約時間 18:07 開市前預測、09:37 隔夜時段檢討、
#     16:07 RTH 收市檢討、17:07 全日收市檢討）：檢討的截止時間、標題、分段（隔夜／RTH）與文字的市場名稱都由 MARKETS['reviews'] 決定，
#     恒指的 12:00／16:30／03:00 不變。
#   * 2026-10-08 — [R130] 日內引擎按市場切換（為 ES 5 分 K 推送做準備）：交易日起點（HK 09:00／US 18:00）、15 分鐘變異比例
#     （US 用 Dukascopy USA500 最近 250 日）、C 時間點（US 16:00 RTH 收市）、回測準確率（research/us_futures/hl_signal_us）、通知文字的市場名稱、
#     蛇日切法（US 整段一天不分日夜）、5 分 K 封存跨日讀取（US 前一天 18:00 起）都由 MARKETS 決定；ES 頁有 5 分 K 快照就顯示現價、
#     高低位訊號與紙上交易（沒有就照舊只顯示日線）。本地餵價腳本 futu/mt5_push.py（MT5 差價合約 M5 → K_5M／K_SESSION 封包）。
#   * 2026-10-08 — [R129] 只有日線的市場（ES）：交易日進行中但還沒有今天的 K（日線收市後才推）→ 預測與卡標題用今天，不再跳到下一個交易日。
#   * 2026-10-06 — [R128] 收市後、下一個交易日未開（恒指 03:00–09:00）：波幅頁改顯示下一個交易日的開市前預測，最新交易日標「已完結」、
#     狀態「休市／未開市」（之前要到 09:00 才換日，07:53 記下的預測在頁上看不到，而且推送仍在所以誤標「交易中」）。
#   * 2026-10-09 — [R132] 📄 八陣圖策略書（投資人展示頁）改由本服務託管：?view=factsheet 供應 factsheet.html（靜態、不讀任何狀態），
#     投資人用 tnt-hk.com 網址直接開、不用登入 Claude。內容只含回測指標與風險揭露，不含進出場規則；不放進頁頂導覽列（只給連結）。
#   * 2026-10-12 — [R158] 🇺🇸 NQ 波幅頁（?view=nq_range，代號 US.NQ_FRONT）：版面與 ES 頁完全相同（MARKETS["NQ"] 複製 US 設定，
#     key 仍是 US → 時區、交易日切法、高低位分布、四次檢討都跟 ES），只換名稱、每點 US$20、週期權行使價間距 100、對照用 VXN。
#     futu_market() 看代號前綴 US.NQ／US.MNQ。數據由本機 futu/mt5_push.py（MT5_SYMBOLS 加 NAS100ft:US.NQ_FRONT）每 5 分鐘推入。
#   * 2026-10-08 — [R131] ⚔️ 八陣圖指令台改由本服務託管（?view=bazhentu，bazhentu.html），tnt-hk.com 直接開、不用登入 Claude；
#     通道數據 ?view=bazhentu&format=json 轉發蛇蟠陣分支 levels.json（公開 repo），快取 120 秒、GCS 後備。商品加小恒指、實倉改數字輸入。
#   * 2026-10-05 — [R127] 🇺🇸 ES 波幅頁（?view=es_range，代號 US.ES_FRONT）：與風揚陣恒指頁同一套程式，加「市場設定」（MARKETS）——
#     美股用紐約時間、交易日 = CME 全段（前一天 18:00 至 17:00，日期取收市那天）、不用港股日曆、開市前紀錄時段 18:00–19:00 ET。
#     數據由 GitHub Actions（es_daily_push.yml，yfinance ES=F 日線）以 K_SESSION 封包每日推入；沒有 5 分 K，所以沒有日內訊號、
#     紙上交易與四個方向（頁上註明）。所有頁頂連結加「🇺🇸 ES 波幅」。
#   * 2026-10-05 — [R126] ✓ 的門檻按時間長度分：今日 1%、本週 2%、本月 4%（HL_OK_PCT_BY；誤差約與交易日數的平方根成正比，
#     真實數據高位誤差中位日 0.52%、週 1.2%、月 2.1%；用這三個門檻，高低都在門檻內的比率日 65%、週 60%、月 59%）。
#   * 2026-10-05 — [R125] 過去 7 次表：實際高／低下面的差距加百分比（差距 ÷ 預測）；綠字 ✓ 改為「相差 1% 以內」才給，
#     超過 1% 紅字（↑ 實際較高、↓ 較低）；統計行加「高、低都在 1% 內」的比率（HL_OK_PCT）。預計範圍與落在範圍的統計不變。
#   * 2026-10-05 — [R124] 本週／本月卡加「🔄 最新預測」（邊走邊改）：已出現的高／低 ＋ 剩餘日子的預測（今日 R̂ × √剩餘日數 × 過去比例），
#     比例用過去各段每一天的「（之後的高 − 當日收）÷ 剩餘預測」逐段前推校準；段首的原始預測照舊留在表裡計分。
#     更新後範圍的分位 ROLL_BAND_Q（週 2%、月 5%）。真實數據（逐段前推，走到一半時評分）：週範圍寬 2,114 → 867 點、高低都中 97%；
#     月 4,082 → 1,647 點、96%；高位平均差週 159 點、月 193 點。
#   * 2026-10-05 — [R123] 本週／本月的高位／低位預計範圍再擴闊：分位由 2% 改 1%（HL_BAND_Q_PERIOD）。逐段前推：週兩邊同時 87% → 89%
#     （高 95%、低 92%，平均範圍寬 1,666 → 2,114 點）；月 73% → 82%（只有 22 段，1% 分位等於歷史極值）。今日不變（2%）。
#     注意：擴闊範圍只提高「落在範圍內」的比率，不會縮小實際與預測的差距（週高位平均差 365 點、月 807 點是預測本身的誤差）。
#   * 2026-10-05 — [R122] 過去 7 次表：實際高／實際低下面多一行「實際 − 預測」的差距，實際比預測高 → 綠字、低 → 紅字（日、週、月）。
#   * 2026-10-05 — [R121] 過去 7 次表：實際高／實際低落在範圍內 → 綠字加 ✓，跑出範圍照舊紅字加 ↑／↓；拿走「結果」欄（日、週、月）。
#   * 2026-10-05 — [R120] 本週／本月卡與今日卡同一套項目：加預測高位／低位與預計範圍（週、月的（高−段首昨收）÷R、（段首昨收−低）÷R
#     比例逐段前推校準，PERIOD_CAL_MIN 段後才評分），過去 7 次表同樣列預測高／實際高／預測低／實際低，✅ = 兩邊都落在範圍。
#   * New GCS objects (legacy files are left untouched):
#       zhuge_gate_state.json, pyramid_state.json, gcp_decision_log.json,
#       ai_training/pending_signals_v2.json, cache/ff_calendar_thisweek.json
# =============================================================================
import base64
import bisect
import csv
import html
import io
import json
import math
import os
import random
import re
import time
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import functions_framework
import requests
from flask import jsonify
from google.api_core.exceptions import NotFound, PreconditionFailed
from google.cloud import storage


# =============================================================================
# ⚙️ Configuration (all overridable with environment variables)
# =============================================================================
def _env_str(name, default):
    value = os.environ.get(name)
    return default if value is None or value.strip() == "" else value.strip()


def _env_int(name, default):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


# --- Auth (unchanged; security out of scope) ---------------------------------
GCP_SECRET_TOKEN = os.environ.get("WEBHOOK_SECRET_TOKEN", "123456")


# --- Storage ---------------------------------------------------------------------
BUCKET_NAME = "zhuge-risk-manager-bucket"


UTC = timezone.utc
NY_TZ = ZoneInfo("America/New_York")


# =============================================================================
# 🧰 Utilities
# =============================================================================
def now_ts():
    return time.time()


def fmt_utc(ts=None, fmt="%Y-%m-%d %H:%M:%S"):
    return datetime.fromtimestamp(now_ts() if ts is None else ts, UTC).strftime(fmt)


def to_float(value, default=None):
    """Safe float parse: None/''/'N/A'/NaN/bool -> default.  [R23]"""
    if value is None or isinstance(value, bool):
        return default
    try:
        result = float(value)
    except (TypeError, ValueError):
        return default
    return result if math.isfinite(result) else default


def esc(value):
    return html.escape("" if value is None else str(value))


def fmt_num(value, spec="{:,.2f}"):
    number = to_float(value)
    return "—" if number is None else spec.format(number)


def countdown_text(seconds):
    seconds = int(abs(seconds))
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60
    if days:
        return f"{days} 天 {hours} 小時"
    if hours:
        return f"{hours} 小時 {minutes} 分鐘"
    return f"{minutes} 分鐘"


# =============================================================================
# 💾 GCS layer — every read-modify-write is generation-checked  [R35 R36 R50]
# =============================================================================
class StorageError(Exception):
    pass


_storage_client = None
TEXT_CONTENT_TYPE = "text/plain; charset=utf-8"


def _bucket():
    global _storage_client
    if _storage_client is None:
        _storage_client = storage.Client()
    return _storage_client.bucket(BUCKET_NAME)


def gcs_read_text(name):
    """Return the object's text, None if it does not exist. Raises StorageError."""
    try:
        blob = _bucket().get_blob(name)
        if blob is None:
            return None
        return blob.download_as_bytes().decode("utf-8")
    except NotFound:
        return None
    except Exception as exc:
        raise StorageError(f"read {name}: {exc}") from exc


def gcs_read_json(name, default):
    text = gcs_read_text(name)
    if text is None or not text.strip():
        return default
    try:
        return json.loads(text)
    except ValueError as exc:
        raise StorageError(f"corrupt JSON in {name}: {exc}") from exc


def gcs_write_text(name, text):
    try:
        _bucket().blob(name).upload_from_string(text, content_type=TEXT_CONTENT_TYPE)
    except Exception as exc:
        raise StorageError(f"write {name}: {exc}") from exc


def _backoff(attempt):
    time.sleep(random.uniform(0.05, 0.2) * (1.5 ** attempt))


def _load_for_update(name, loads, default_factory, reset_on_corrupt):
    blob = _bucket().get_blob(name)
    if blob is None:
        return 0, default_factory()
    generation = blob.generation
    raw = blob.download_as_bytes(if_generation_match=generation).decode("utf-8")
    if not raw.strip():
        return generation, default_factory()
    try:
        return generation, loads(raw)
    except ValueError as exc:
        if not reset_on_corrupt:
            raise StorageError(f"corrupt data in {name}: {exc}") from exc
        print(f"⚠️ [GCS] {name} 內容損毀，已重設為預設值: {exc}", flush=True)   # [R40]
        return generation, default_factory()


def gcs_update(name, mutate, *, loads=json.loads, dumps=None, default_factory=dict,
               reset_on_corrupt=False, attempts=10):
    """Atomic read-modify-write.

    mutate(data) -> (new_data, result). Return new_data=None to skip the write.
    mutate may run several times (on conflicts), so it must not have side effects.
    Raises StorageError if the object cannot be read or written.
    """
    dumps = dumps or (lambda data: json.dumps(data, ensure_ascii=False))
    for attempt in range(attempts):
        try:
            generation, data = _load_for_update(name, loads, default_factory, reset_on_corrupt)
        except (PreconditionFailed, NotFound):
            _backoff(attempt)
            continue
        except StorageError:
            raise
        except Exception as exc:
            raise StorageError(f"read {name}: {exc}") from exc

        new_data, result = mutate(data)
        if new_data is None:
            return result
        try:
            _bucket().blob(name).upload_from_string(
                dumps(new_data), if_generation_match=generation, content_type=TEXT_CONTENT_TYPE)
            return result
        except PreconditionFailed:
            _backoff(attempt)
        except Exception as exc:
            raise StorageError(f"write {name}: {exc}") from exc
    raise StorageError(f"update {name}: gave up after {attempts} concurrent-write retries")


# =============================================================================
# 🗄️ 外部來源按日封存（MT5 M1、Futu K 線與期權）  [R95]
# -----------------------------------------------------------------------------
# M1 快取只留 M1_HISTORY_MAX（200）根 ≈ 3 小時，Futu 快照只留最新一次。
# 每日彙整（預設分支的 external_data_daily 工作流程）一天只拉一次，所以
# 另存一份按日切的封存：archive/<source>/<instrument>/<日期>.json。
# 日期用來源自己的時區：MT5 = 券商伺服器時間，Futu = 美東（time_key 本身）。
# ⚠️ 封存寫不進去只記 Log，絕不擋交易流程。
# =============================================================================
ARCHIVE_PREFIX = "archive"
ARCHIVE_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ARCHIVE_SAFE_RE = re.compile(r"[^A-Za-z0-9._-]")


def archive_blob_name(source, instrument, day):
    return (f"{ARCHIVE_PREFIX}/{ARCHIVE_SAFE_RE.sub('_', source)}/"
            f"{ARCHIVE_SAFE_RE.sub('_', instrument)}/{day}.json")


def archive_merge(source, instrument, day, rows, key_fields):
    """Merge rows into one day's archive by key (later rows win). Returns the row count.
    Raises StorageError."""
    if not rows or not ARCHIVE_DATE_RE.match(str(day)):
        return 0

    def key_of(row):
        return tuple(str(row.get(field)) for field in key_fields)

    def mutate(existing):
        merged = {key_of(row): row for row in (existing if isinstance(existing, list) else [])
                  if isinstance(row, dict)}
        before = dict(merged)
        for row in rows:
            merged[key_of(row)] = row
        if merged == before:
            return None, len(merged)
        ordered = [merged[key] for key in sorted(merged)]
        return ordered, len(ordered)

    return gcs_update(archive_blob_name(source, instrument, day), mutate, default_factory=list)


def archive_list(day):
    """{'<source>/<instrument>': rows} for every archive object of that day."""
    if not ARCHIVE_DATE_RE.match(str(day)):
        return {}
    suffix = f"/{day}.json"
    try:
        blobs = list(_bucket().list_blobs(prefix=f"{ARCHIVE_PREFIX}/", match_glob=f"**{suffix}"))
    except Exception as exc:
        raise StorageError(f"list {ARCHIVE_PREFIX}/: {exc}") from exc
    result = {}
    for blob in blobs:
        name = getattr(blob, "name", "")
        if not name.endswith(suffix):
            continue
        parts = name.split("/")
        if len(parts) != 4:
            continue
        rows = gcs_read_json(name, [])
        result[f"{parts[1]}/{parts[2]}"] = rows if isinstance(rows, list) else []
    return result


def handle_archive_api_get(req):
    day = str(req.args.get("date") or fmt_utc(fmt="%Y-%m-%d"))
    if not ARCHIVE_DATE_RE.match(day):
        return _json_response({"status": "error", "message": "date must be YYYY-MM-DD"}, 400)
    try:
        data = archive_list(day)
    except StorageError as exc:
        log_event(f"⚠️ [封存讀取失敗] {exc}", severity="ERROR", component="archive")
        return _json_response({"status": "error", "message": "storage read failed"}, 503)
    return _json_response({"status": "ok", "date": day, "generated_utc": fmt_utc(),
                           "series": {key: len(rows) for key, rows in data.items()},
                           "data": data}, 200)


# =============================================================================
# 📡 Futu OpenD 行情（本地 push_to_gcp.py 推上來的 K 線與期權 IV）  [R94]
# -----------------------------------------------------------------------------
# 之前 action=futu_data 沒有處理器：回 HTTP 200 + status "ignored"，資料直接丟掉，
# 本地腳本只看狀態碼就印「大滿貫成功」。現在：驗權杖 → 清洗 → 存 GCS →
# 回 status "stored"，控制台與 ?view=futu&format=json 看得到。
# ⚠️ 只存、只顯示：不進電閘、不進錦囊、不影響任何下單。QQQ 不是 XAUUSD，
#    要拿它當訊號之前先回測。
# =============================================================================
FUTU_SNAPSHOT_FILE = "futu/latest_snapshot.json"
FUTU_SYMBOL_DIR = "futu/snapshots"                                     # [R95] 每個代號一份最新快照
FUTU_MAX_BARS = max(1, _env_int("FUTU_MAX_BARS", 500))
FUTU_MAX_OPTIONS = 200
FUTU_STALE_SEC = max(60, _env_int("FUTU_STALE_SEC", 900))           # 推送間隔 300 秒 × 3
FUTU_BAR_FIELDS = ("open", "high", "low", "close", "volume")
FUTU_OPTION_FIELDS = ("strike", "iv", "delta", "gamma", "vega", "theta",
                      "last", "bid", "ask", "volume", "open_interest")


def _futu_text(value, max_len):
    return str(value if value is not None else "").strip()[:max_len]


def futu_clean_bars(raw):
    """Futu K 線（DataFrame.to_dict('records')）→ 依 time_key 排序、去重、只留最後 FUTU_MAX_BARS 根。"""
    if not isinstance(raw, list):
        return []
    bars = {}
    for row in raw:
        if not isinstance(row, dict):
            continue
        time_key = _futu_text(row.get("time_key") or row.get("time"), 19)
        close = to_float(row.get("close"))
        if not time_key or close is None:
            continue
        bar = {"time_key": time_key}
        bar.update({field: to_float(row.get(field)) for field in FUTU_BAR_FIELDS})
        bars[time_key] = bar                      # 同一根重複送 → 留最後一份
    return [bars[key] for key in sorted(bars)][-FUTU_MAX_BARS:]


def futu_clean_options(payload):
    """新版腳本送 options（清單，含 strike / iv / delta…）；舊版只送 options_iv {code: iv}。"""
    rows = []
    raw = payload.get("options")
    if isinstance(raw, list):
        for row in raw[:FUTU_MAX_OPTIONS]:
            if not isinstance(row, dict):
                continue
            code = _futu_text(row.get("code"), 40)
            if not code:
                continue
            item = {"code": code,
                    "option_type": _futu_text(row.get("option_type"), 4).upper(),
                    "expiry": _futu_text(row.get("expiry"), 10)}
            item.update({field: to_float(row.get(field)) for field in FUTU_OPTION_FIELDS})
            rows.append(item)
    legacy = payload.get("options_iv")
    if not rows and isinstance(legacy, dict):
        for code, iv in list(legacy.items())[:FUTU_MAX_OPTIONS]:
            code = _futu_text(code, 40)
            if code:
                rows.append({"code": code, "iv": to_float(iv)})
    return rows


def handle_futu_data(payload):
    """權杖已在 _dispatch_post 驗過。成功 → 200 stored；沒內容 → 422；寫不進 GCS → 503。"""
    symbol = _futu_text(payload.get("symbol"), 32).upper()
    if not symbol:
        return jsonify({"status": "error", "message": "futu_data: missing symbol"}), 422
    bars = futu_clean_bars(payload.get("data"))
    options = futu_clean_options(payload)
    if not bars and not options:
        return jsonify({"status": "error", "message": "futu_data: no usable bars or options"}), 422

    ivs = [row["iv"] for row in options if row.get("iv")]
    warnings = []
    if options and not ivs:
        warnings.append("所有期權 IV 都是 0 或空值（舊版腳本讀錯欄位名稱）")
    latest = bars[-1] if bars else {}
    snapshot = {
        "symbol": symbol,
        "source": _futu_text(payload.get("source"), 32) or "futu_opend",
        "kline_type": _futu_text(payload.get("kline_type"), 16),
        "client_time": _futu_text(payload.get("timestamp"), 32),
        "script_version": _futu_text(payload.get("script_version"), 16),
        "received_utc": fmt_utc(),
        "received_ts": now_ts(),
        "bars": bars,
        "options": options,
        "warnings": warnings,
    }
    daily = snapshot["kline_type"].upper() not in ("", "K_5M")    # [R96][R97][R100] 只有 5 分 K 更新即時快照
    try:
        if not daily:
            text = json.dumps(snapshot, ensure_ascii=False)
            gcs_write_text(FUTU_SNAPSHOT_FILE, text)
            gcs_write_text(futu_symbol_file(symbol), text)        # [R95] 多代號各一份
    except StorageError as exc:
        log_event(f"⚠️ [Futu 行情寫入失敗] {exc}", severity="ERROR", component="futu")
        return jsonify({"status": "error", "message": "storage write failed"}), 503
    warnings.extend(futu_archive(snapshot))
    if isinstance(payload.get("trading_calendar"), dict):              # [R99] 本地腳本送來的港股交易日曆
        warnings.extend(futu_calendar_save(payload["trading_calendar"]))
    if snapshot["kline_type"].upper() == "K_SESSION" and symbol.endswith(FUTU_SERIES_SUFFIX):
        warnings.extend(futu_daily_merge(symbol, bars, snapshot["source"]))
        warnings.extend(futu_forecast_log(symbol, bars))            # [R98] 當天預測只記一次
    if not daily and symbol.endswith(FUTU_SERIES_SUFFIX):            # [R101] 高低位是否已出現
        warnings.extend(futu_peak_update(symbol))
        warnings.extend(futu_paper_update(symbol))                   # [R116] 紙上交易跟新 K 線走
    if snapshot["kline_type"].upper() == "K_1M" and symbol == DIZAI_SYMBOL:   # [R137] 地載陣前向測試
        warnings.extend(dizai_update(symbol))

    log_event(f"📡 [Futu 行情] {symbol} K線 {len(bars)} 根（最新 {latest.get('time_key', '—')} "
              f"收 {fmt_num(latest.get('close'))}）期權 {len(options)} 檔（IV 有值 {len(ivs)}）",
              severity="WARNING" if warnings else "INFO", component="futu", symbol=symbol,
              bars=len(bars), options=len(options), iv_count=len(ivs))
    return jsonify({"status": "stored", "symbol": symbol, "bars": len(bars),
                    "latest_time": latest.get("time_key"), "latest_close": latest.get("close"),
                    "options": len(options), "iv_count": len(ivs), "warnings": warnings}), 200


# =============================================================================
# [R374] 富途數據 VM 研究數據上載（使用者 11-15「VM 開 GCS 權限」→ 揀「加上載端點」）。
# VM 冇服務帳戶、唔改 IAM；VM 用現有 webhook 權杖推，只准寫 futu/research/ 底下嘅文字檔。只存，唔影響下單。
# 封包：{"action":"futu_research_upload","token":…,"name":"southbound/daily.csv","content":"…"}
#       大檔可分段：加 "part": 0,1,2…（每段存做 <name>.partNNN），天覆陣讀時按序接返。
# =============================================================================
FUTU_RESEARCH_PREFIX = "futu/research/"
FUTU_RESEARCH_MAX_CHARS = 8_000_000           # Cloud Run 請求上限 32MB；每段 ≤ 8 百萬字元
FUTU_RESEARCH_EXT = (".csv", ".json", ".jsonl", ".txt", ".md")
_FUTU_RESEARCH_NAME = re.compile(r"^[A-Za-z0-9_\-]+(?:/[A-Za-z0-9_\-.]+)*$")


def futu_research_object_name(name, part=None):
    """→ 物件名或 None（名唔合規）。只准 futu/research/ 底下、指定副檔名、冇「..」。"""
    name = str(name or "").strip().lstrip("/")
    if name.startswith(FUTU_RESEARCH_PREFIX):
        name = name[len(FUTU_RESEARCH_PREFIX):]
    if (not name or len(name) > 160 or ".." in name or not _FUTU_RESEARCH_NAME.match(name)
            or not name.lower().endswith(FUTU_RESEARCH_EXT)):
        return None
    obj = FUTU_RESEARCH_PREFIX + name
    if part is not None:
        try:
            p = int(part)
        except (TypeError, ValueError):
            return None
        if not 0 <= p <= 999:
            return None
        obj += f".part{p:03d}"
    return obj


def handle_futu_research_upload(payload):
    """權杖已在 _dispatch_post 驗過。成功 → 200 stored；名／內容唔啱 → 422；寫唔入 → 503。"""
    obj = futu_research_object_name(payload.get("name"), payload.get("part"))
    if not obj:
        return jsonify({"status": "error", "message": "futu_research_upload: bad name (futu/research/ 底下、"
                        + "／".join(FUTU_RESEARCH_EXT) + "、唔准 ..)"}), 422
    content = payload.get("content")
    if not isinstance(content, str) or not content:
        return jsonify({"status": "error", "message": "futu_research_upload: missing content"}), 422
    if len(content) > FUTU_RESEARCH_MAX_CHARS:
        return jsonify({"status": "error", "message": f"futu_research_upload: content > {FUTU_RESEARCH_MAX_CHARS} chars, 請分段（part）"}), 422
    try:
        gcs_write_text(obj, content)
    except StorageError as exc:
        log_event(f"⚠️ [富途研究數據寫入失敗] {exc}", severity="ERROR", component="futu_research")
        return jsonify({"status": "error", "message": "storage write failed"}), 503
    lines = content.count("\n") + (0 if content.endswith("\n") else 1)
    log_event(f"🗂️ [富途研究數據] {obj} {len(content)} 字元 {lines} 行", component="futu_research")
    return jsonify({"status": "stored", "object": obj, "chars": len(content), "lines": lines}), 200


# =============================================================================
# [R147] 富途持倉風險（gcp_ib/auto_risk.py 推上嚟）。只存、唔顯示、唔影響下單。
# =============================================================================
FUTU_RISK_FILE = "futu/risk/latest.json"
FUTU_RISK_HISTORY_DIR = "futu/risk/history"
FUTU_STRESS_FILE = "ops/risk/stress_latest.json"                     # [R193] 壓力情景（私人，晨會簡報讀）
FUTU_RISK_MAX_REPORT = 60000
FUTU_RISK_METRIC_KEYS = ("quotes_fetched", "pnl", "equity", "hard_stop", "gap", "futu_equity", "cushion",
                         "maintenance_margin")
FUTU_MARGIN_STATE_FILE = "futu/risk/margin_alert.json"                 # [R149] 保證金緩衝警報狀態
FUTU_MARGIN_WARN = _env_int("FUTU_MARGIN_WARN", 60000)
FUTU_MARGIN_CRIT = _env_int("FUTU_MARGIN_CRIT", 20000)
FUTU_MARGIN_CLEAR = _env_int("FUTU_MARGIN_CLEAR", 80000)
FUTU_MARGIN_FLATTEN = _env_int("FUTU_MARGIN_FLATTEN", 60000)   # [R175] RISK_LADDER Ⓓ：低過呢條唔接受補倉代替全平
FUTU_MARGIN_STEP = max(1, _env_int("FUTU_MARGIN_STEP", 10000))


def _futu_risk_clean_metrics(raw):
    raw = raw if isinstance(raw, dict) else {}
    out = {}
    for key in FUTU_RISK_METRIC_KEYS:
        value = raw.get(key)
        out[key] = _futu_text(value, 32) if key == "quotes_fetched" else to_float(value)
    for key in ("stop_use", "margin_hit"):
        src = raw.get(key) if isinstance(raw.get(key), dict) else {}
        out[key] = {_futu_text(k, 40): to_float(v) for k, v in list(src.items())[:10]}
    src = raw.get("stop_detail") if isinstance(raw.get("stop_detail"), dict) else {}      # [R262] R260 止損線用咗邊幾隻腿、咩價
    out["stop_detail"] = {_futu_text(k, 40): _futu_text(v, 300) for k, v in list(src.items())[:10]}
    src = raw.get("mhi_lots") if isinstance(raw.get("mhi_lots"), dict) else {}
    out["mhi_lots"] = {_futu_text(k, 24): to_float(v) for k, v in list(src.items())[:6]}
    src = raw.get("delta_parts") if isinstance(raw.get("delta_parts"), dict) else {}      # [R154] 三個 Δ
    out["delta_parts"] = {_futu_text(k, 24): to_float(v) for k, v in list(src.items())[:6]}
    src = raw.get("delta") if isinstance(raw.get("delta"), dict) else {}
    out["delta"] = {_futu_text(k, 60): [to_float(x) for x in (v if isinstance(v, (list, tuple)) else [v])[:2]]
                    for k, v in list(src.items())[:10]}
    src = raw.get("stress") if isinstance(raw.get("stress"), dict) else None    # [R193] 每日壓力情景（FUND_SOP 二之三 C）
    if src is not None:
        lines = src.get("lines") if isinstance(src.get("lines"), dict) else {}
        out["stress"] = {"night": bool(src.get("night")),
                         "lines": {_futu_text(k, 4): to_float(v) for k, v in list(lines.items())[:4]},
                         "scenarios": [{"name": _futu_text(r.get("name"), 40), "cushion_after": to_float(r.get("cushion_after")),
                                        "ladder": _futu_text(r.get("ladder"), 2)}
                                       for r in (src.get("scenarios") or [])[:12] if isinstance(r, dict)]}
    src = raw.get("futu_acc_pl") if isinstance(raw.get("futu_acc_pl"), dict) else None   # [R259] R373 富途戶口層面盈虧（二次校對）
    if src is not None:
        out["futu_acc_pl"] = {_futu_text(k, 24): {"currency": _futu_text((v or {}).get("currency"), 8),
                                                   "unrealized_pl": to_float((v or {}).get("unrealized_pl")),
                                                   "realized_pl": to_float((v or {}).get("realized_pl"))}
                              for k, v in list(src.items())[:4] if isinstance(v, dict)}
    src = raw.get("sec") if isinstance(raw.get("sec"), dict) else None          # [R214] 證券戶口（R205），只存私人 GCS
    if src is not None:
        out["sec"] = {"equity": to_float(src.get("equity")), "maintenance_margin": to_float(src.get("maintenance_margin")),
                      "cushion": to_float(src.get("cushion")), "ladder": _futu_text(src.get("ladder"), 2),
                      "exposed": bool(src.get("exposed"))}
    return out


# [R184] CME 延遲報價中轉：ib-data VM（IB 延遲行情，只讀）推上嚟，使用者部機 auto_risk 攞返去計風險。
#   VM：action=cme_watchlist 攞富途實倉嘅 CME 代碼 → IB 抓報價 → action=cme_quotes 存；部機：action=cme_quotes_get 讀。
#   三個都要權杖；只係公開市場報價同合約代碼，冇金額。
CME_QUOTES_FILE = "futu/ext/cme_quotes.json"
CME_CODE_RE = re.compile(r"^US\.(ES|MES)\d{4}$|^US\.(EW\d{4}|EX\d{5})[CP]\d+x\d$")


def handle_cme_watchlist(payload):
    """回傳富途最新快照入面嘅 CME 期貨／期貨期權代碼（俾 VM 決定抓邊啲）。"""
    try:
        doc = gcs_read_json(FUTU_RISK_FILE, {})
    except StorageError:
        return jsonify({"status": "error", "message": "storage read failed"}), 503
    codes = sorted({str(r.get("code")) for r in (doc.get("positions") or []) if isinstance(r, dict)
                    and CME_CODE_RE.match(str(r.get("code") or "")) and to_float(r.get("qty"))})
    for c in ("US.ES2612",):                                          # 標的價一定要有（冇倉都抓）
        if c not in codes:
            codes.append(c)
    return jsonify({"status": "ok", "codes": codes, "run_hkt": doc.get("run_hkt")}), 200


def handle_cme_quotes(payload):
    """存 VM 推上嚟嘅 CME 延遲報價（最多 30 張合約）。"""
    raw = payload.get("quotes") if isinstance(payload.get("quotes"), dict) else {}
    quotes = {}
    for code, q in list(raw.items())[:30]:
        if not (isinstance(q, dict) and CME_CODE_RE.match(str(code))):
            continue
        row = {k: to_float(q.get(k)) for k in ("bid", "ask", "last", "close")}
        row["md_type"] = int(to_float(q.get("md_type")) or 0)
        row["quote_time"] = _futu_text(q.get("quote_time"), 25)
        row["local_symbol"] = _futu_text(q.get("local_symbol"), 24)
        quotes[str(code)] = row
    if not quotes:
        return jsonify({"status": "error", "message": "cme_quotes: no valid quotes"}), 422
    doc = {"fetched_utc": _futu_text(payload.get("fetched_utc"), 25), "received_utc": fmt_utc(), "received_ts": now_ts(),
           "source": _futu_text(payload.get("source") or "IB 延遲行情", 40), "quotes": quotes}
    try:
        gcs_write_text(CME_QUOTES_FILE, json.dumps(doc, ensure_ascii=False))
    except StorageError as exc:
        log_event(f"⚠️ [CME 報價寫入失敗] {exc}", severity="ERROR", component="cme_quotes")
        return jsonify({"status": "error", "message": "storage write failed"}), 503
    return jsonify({"status": "stored", "count": len(quotes)}), 200


def handle_cme_quotes_get(payload):
    """俾使用者部機 auto_risk 讀最新 CME 報價（冇就回空）。"""
    try:
        doc = gcs_read_json(CME_QUOTES_FILE, {})
    except StorageError:
        return jsonify({"status": "error", "message": "storage read failed"}), 503
    return jsonify({"status": "ok", **(doc if isinstance(doc, dict) else {})}), 200


def handle_futu_risk(payload):
    """權杖已在 _dispatch_post 驗過。存最新一份＋按日記指標。沒內容 → 422；寫不進 GCS → 503。"""
    metrics = _futu_risk_clean_metrics(payload.get("metrics"))
    report = payload.get("report") if isinstance(payload.get("report"), str) else ""
    if metrics.get("equity") is None and not report:
        return jsonify({"status": "error", "message": "futu_risk: missing metrics/report"}), 422
    alerts = payload.get("alerts") if isinstance(payload.get("alerts"), dict) else {}
    alerts = {_futu_text(k, 60): _futu_text(v, 200) for k, v in list(alerts.items())[:20]}
    positions = [row for row in (payload.get("positions") or [])[:50] if isinstance(row, dict)]
    run_hkt = _futu_text(payload.get("run_hkt"), 19)
    try:                                                              # [R149] 上一份嘅警報，用嚟判斷要唔要發 Telegram
        prev = gcs_read_json(FUTU_RISK_FILE, {})
        prev_alerts = prev.get("alerts") if isinstance(prev, dict) and isinstance(prev.get("alerts"), dict) else {}
        prev_unmatched = {r["code"] for r in futu_team_assign((prev or {}).get("positions") if isinstance(prev, dict) else [])
                          if r["team"] == FUTU_TEAM_UNMATCHED}
    except StorageError:
        prev_alerts = prev_unmatched = None                           # 讀唔到就唔發，免得重複轟炸
    doc = {"run_hkt": run_hkt, "received_utc": fmt_utc(), "received_ts": now_ts(),
           "script_version": _futu_text(payload.get("script_version"), 16),
           "metrics": metrics, "alerts": alerts, "positions": positions,
           "report": report[:FUTU_RISK_MAX_REPORT]}
    try:
        gcs_write_text(FUTU_RISK_FILE, json.dumps(doc, ensure_ascii=False, default=str))
    except StorageError as exc:
        log_event(f"⚠️ [富途風險寫入失敗] {exc}", severity="ERROR", component="futu_risk")
        return jsonify({"status": "error", "message": "storage write failed"}), 503
    warnings = []
    if metrics.get("stress"):                                         # [R193] 另存一份畀晨會簡報；失敗唔影響主流程
        try:
            gcs_write_text(FUTU_STRESS_FILE, json.dumps({"asof_hkt": run_hkt, "cushion": metrics.get("cushion"),
                                                         **metrics["stress"]}, ensure_ascii=False))
        except StorageError:
            warnings.append("stress_write_failed")
    day = run_hkt[:10] if ARCHIVE_DATE_RE.match(run_hkt[:10]) else fmt_utc(fmt="%Y-%m-%d")
    row = {"run_hkt": run_hkt or doc["received_utc"], **{k: metrics.get(k) for k in FUTU_RISK_METRIC_KEYS},
           "delta": metrics["delta"], "stop_use": metrics["stop_use"], "alerts": sorted(alerts)}

    def mutate(existing):
        rows = [r for r in (existing if isinstance(existing, list) else []) if isinstance(r, dict)
                and r.get("run_hkt") != row["run_hkt"]]
        return rows + [row], len(rows) + 1

    try:
        gcs_update(f"{FUTU_RISK_HISTORY_DIR}/{day}.json", mutate, default_factory=list)
    except StorageError as exc:
        warnings.append("按日紀錄寫入失敗（最新一份已存）")
        log_event(f"⚠️ [富途風險紀錄失敗] {exc}", severity="WARNING", component="futu_risk")
    try:                                                              # [R262] 複式記帳分界（開市前快照）
        futu_ledger_store(doc)
    except StorageError as exc:
        warnings.append("記帳分界寫入失敗")
        log_event(f"⚠️ [記帳分界寫入失敗] {exc}", severity="WARNING", component="futu_risk")
    sent = None
    margin_sent = futu_margin_alert(run_hkt, metrics, warnings)
    unmatched = [r for r in futu_team_assign(positions) if r["team"] == FUTU_TEAM_UNMATCHED]    # [R151]
    new_unmatched = [r for r in unmatched if prev_unmatched is not None and r["code"] not in prev_unmatched]
    if new_unmatched and not tg_send_hk(futu_unmatched_text(run_hkt, new_unmatched)):
        warnings.append("未配對持倉 Telegram 未發出")
    if prev_alerts is not None and not payload.get("client_telegram"):
        text = futu_risk_alert_text(run_hkt, metrics, alerts, prev_alerts)
        if text:
            sent = tg_send_hk(text)
            if not sent:
                warnings.append("Telegram 未發出（Cloud Run 冇設 TG_BOT_TOKEN／TG_CHAT_ID 或者發送失敗）")
    log_event(f"🛡️ [富途持倉風險] {run_hkt} 權益 {fmt_num(metrics.get('equity'))} 緩衝 {fmt_num(metrics.get('cushion'))} "
              f"警報 {len(alerts)}", severity="WARNING" if alerts else "INFO", component="futu_risk")
    return jsonify({"status": "stored", "run_hkt": run_hkt, "alerts": len(alerts), "telegram": sent,
                    "margin_telegram": margin_sent,
                    "warnings": warnings}), 200


def futu_margin_alert(run_hkt, metrics, warnings):
    """[R149] 富途期貨戶口保證金緩衝警報（有遲滯、逐級、每跌一格先再發）。回傳有冇發 Telegram（None＝唔使發）。"""
    cushion = metrics.get("cushion")
    if cushion is None:
        return None
    try:
        state = gcs_read_json(FUTU_MARGIN_STATE_FILE, {})
    except StorageError as exc:
        warnings.append("保證金警報狀態讀取失敗（今次唔發）")
        log_event(f"⚠️ [保證金警報狀態] {exc}", severity="WARNING", component="futu_risk")
        return None
    state = state if isinstance(state, dict) else {}
    active, level, last = state.get("active"), state.get("level"), to_float(state.get("last_sent_cushion"))
    new_level = "critical" if cushion < FUTU_MARGIN_CRIT else "warn"
    kind = None
    if not active:
        if cushion < FUTU_MARGIN_WARN:
            kind, active, level = "start", True, new_level
    elif cushion >= FUTU_MARGIN_CLEAR:
        kind, active, level = "clear", False, None
    elif new_level == "critical" and level != "critical":
        kind, level = "escalate", "critical"
    elif last is not None and cushion <= last - FUTU_MARGIN_STEP:
        kind, level = "step", new_level if level != "critical" or new_level == "critical" else level
    if kind is None:
        return None
    text = futu_margin_text(kind, level, run_hkt, metrics)
    sent = tg_send_hk(text)
    if not sent:
        warnings.append("保證金警報 Telegram 未發出（Cloud Run 冇設 TG_BOT_TOKEN／TG_CHAT_ID 或者發送失敗）")
    new_state = {"active": active, "level": level, "last_sent_cushion": cushion if active else None,
                 "last_kind": kind, "last_run_hkt": run_hkt, "updated_utc": fmt_utc(), "telegram": sent}
    try:
        gcs_write_text(FUTU_MARGIN_STATE_FILE, json.dumps(new_state, ensure_ascii=False))
    except StorageError as exc:
        warnings.append("保證金警報狀態寫入失敗")
        log_event(f"⚠️ [保證金警報狀態] {exc}", severity="WARNING", component="futu_risk")
    log_event(f"🧯 [保證金緩衝警報] {kind} {level} 緩衝 {fmt_num(cushion, '{:,.0f}')}", severity="WARNING",
              component="futu_risk", telegram=sent)
    return sent


def futu_topup_line(cushion, level):
    """[R175] 補倉建議（RISK_LADDER.md §5）：補到 FUTU_MARGIN_CLEAR，向上取整到 1 萬。只係資訊。"""
    c = to_float(cushion)
    if c is None or c >= FUTU_MARGIN_WARN:
        return None
    amt = int(-(-(FUTU_MARGIN_CLEAR - c) // 10000) * 10000)
    if c < FUTU_MARGIN_FLATTEN:
        return f"💰 補倉：已穿 Ⓓ 線（{FUTU_MARGIN_FLATTEN:,}），唔接受補倉代替全平；平倉後再入金 HK${amt:,} 補返緩衝。"
    if level == "critical":
        return f"💰 補倉：30 分鐘內入金 HK${amt:,}（緩衝補到 {FUTU_MARGIN_CLEAR:,}）可代替 Ⓒ 減半；做唔到就照減半。"
    return f"💰 補倉：建議入金 HK${amt:,}（緩衝補到 {FUTU_MARGIN_CLEAR:,}）或減倉釋放同等保證金；夜盤前完成。"


def futu_margin_text(kind, level, run_hkt, metrics):
    n = lambda v: fmt_num(v, "{:,.0f}")
    head = {"start": "⚠ 富途保證金緩衝偏低", "step": "⚠ 富途保證金緩衝再跌", "escalate": "⛔ 危急：富途保證金緩衝",
            "clear": "✅ 已解除：富途保證金緩衝回升"}[kind]
    if level == "critical" and kind == "step":
        head = "⛔ 危急：富途保證金緩衝再跌"
    lines = [f"【{head}｜影響同一富途戶口全部陣】{run_hkt} HKT",
             f"權益 HK${n(metrics.get('futu_equity'))}｜維持保證金 HK${n(metrics.get('maintenance_margin'))}｜"
             f"緩衝 HK${n(metrics.get('cushion'))}"]
    lots = metrics.get("mhi_lots") or {}
    if lots:
        lines.append("恒指期貨淨手數：" + "、".join(f"{k.replace('HK.', '')} {v:+g}" for k, v in lots.items() if v is not None))
    hit = metrics.get("margin_hit") or {}
    dist = [f"{k}約 {abs(v) * 100:.1f}%" for k, v in hit.items() if isinstance(v, (int, float))]
    if dist and kind != "clear":
        lines.append("蝕光緩衝要：" + "；".join(dist) + "（保證金當不變，實際會更早）")
    if level == "critical" and kind != "clear":
        lines.append("‼️ 可能被追繳保證金／強制平倉。")
    topup = futu_topup_line(metrics.get("cushion"), level) if kind != "clear" else None
    if topup:
        lines.append(topup)
    if kind != "clear":
        lines.append(f"（< {FUTU_MARGIN_WARN:,} 通知、< {FUTU_MARGIN_CRIT:,} 危急；每再跌 {FUTU_MARGIN_STEP:,} 再發；"
                     f"回到 {FUTU_MARGIN_CLEAR:,} 以上解除）")
    lines.append("只係警報，唔會落單；平倉／減倉由你人手做。")
    return "\n".join(lines)


# =============================================================================
# [R151] 總指揮：富途實倉按陣配對。新陣開實倉要喺 POSITIONS.md 登記，再由總指揮加規則。
# =============================================================================
FUTU_TEAM_MANUAL = "使用者人手"
FUTU_TEAM_UNMATCHED = "未配對"
FUTU_TEAM_GIFT = "券商贈送"
FUTU_TEAMS = {   # 顯示次序；desc 會喺策略總表公開
    "雲垂陣": {"icon": "☁️", "link": "?view=yunchui", "desc": "賣出 MHI 月跨式＋MHI 期貨 Δ 對沖（用非即月，淨 Δ 界線 ±0.5 手）；MES 週權跨式",
              "stop": "跨式買回總價 ≥ 2× 權利金"},
    "風揚陣・方向一": {"icon": "🌬️", "desc": "每週五沽下週到期 1σ 恒指週權勒式", "stop": "持有到期、唔止損、唔對沖"},
    "蛇蟠陣": {"icon": "🐍", "desc": "順勢：3 日通道，觸價反手、永遠在場；使用者人手落大恒指期貨（八陣圖指令台）",
              "stop": "按通道反手（人手執行）"},
    "龍飛陣": {"icon": "🐉", "link": "?view=longfei", "desc": "AI 程式自動落單（真倉只限使用者逐隻批准嘅產品）",
              "stop": "每隻日蝕上限＋開倉即掛伺服器端 GTC 止損單（R234）"},   # [R237]
    "虎翼": {"icon": "🐯", "desc": "美股個股 cash-secured 95% put（20–45 日、持有到期；被行使轉 covered call）", "stop": "唔止損；每單 ≤2% 證券總資產、同時 ≤5 單（RISK_LADDER §6e）"},   # [R364]
    FUTU_TEAM_MANUAL: {"icon": "✋", "desc": "使用者自己人手落嘅倉（唔屬任何陣）", "stop": "按 RISK_LADDER 人手額度"},
    FUTU_TEAM_GIFT: {"icon": "🎁", "desc": "券商推廣送嘅股票（唔係交易策略）", "stop": "—"},
    FUTU_TEAM_UNMATCHED: {"icon": "❓", "desc": "配對唔到任何陣；請喺 POSITIONS.md 登記，總指揮會加規則", "stop": "—"},
}
FUTU_MHI_BY_MONTH = "MHI_BY_MONTH"   # [R257] 特殊值：按當刻即月分配（見 futu_mhi_team）


def hk_index_futures_ltd(y, m):
    """港交所指數期貨最後交易日：該月最後一個營業日嘅前一個營業日（只扣週末，未計公眾假期）。"""
    d = date(y + m // 12, m % 12 + 1, 1) - timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    d -= timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def hk_front_month(today):
    """當刻即月（同龍飛陣 roll_days 0 一致：最後交易日當日已經轉去下月）。回傳 (年, 月)。"""
    y, m = today.year, today.month
    if today >= hk_index_futures_ltd(y, m):
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return y, m


FUTU_MHI_LONGFEI_CAP = 10   # [R300] 使用者 10-27 喺總指揮工作階段親口「確認 MHI 10 張、日蝕 HK$30,000」：龍飛陣即月 MHI 最多 10 張；雲垂非即月對沖仍然 1 手


FUTU_MHI_LONGFEI_ROLL_DAYS = 7   # [R302] 使用者 10-27「最後一星期波段用下一月」：同 settings.env ROLL_DAYS_MHI 一致


def longfei_mhi_month(today):
    """[R302] 龍飛陣真倉用嘅 MHI 月份：即月最後交易日 ≤ 今日＋7 日（日曆日）就用下一個月。"""
    y, m = hk_front_month(today)
    if hk_index_futures_ltd(y, m) <= today + timedelta(days=FUTU_MHI_LONGFEI_ROLL_DAYS):
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return y, m


def futu_mhi_team(code, today):
    """[R257] MHI 期貨：龍飛陣月份（R302：即月，最後一星期轉下月）→ 龍飛陣；其他月份 → 雲垂陣。"""
    m = re.match(r"^HK\.MHI(\d{2})(\d{2})$", code or "")
    if m and (2000 + int(m.group(1)), int(m.group(2))) == longfei_mhi_month(today):
        return "龍飛陣", "MHI 即月期貨（AI 真倉）"
    return "雲垂陣", "MHI 期貨 Δ 對沖（非即月）"


FUTU_TEAM_RULES = (   # (代碼正則, 陣, 用途, 最多手數；超出嘅當使用者人手)
    (r"^HK\.MHI\d{6}[CP]\d+$", "雲垂陣", "MHI 月跨式", None),
    (r"^HK\.MHI\d{4}$", FUTU_MHI_BY_MONTH, "MHI 期貨", 1),                  # [R257] 使用者 10-23 方案 a：當刻即月 → 龍飛陣真倉（R300 最多 10 張）；其他月份 → 雲垂陣 Δ 對沖（最多 1 手）
    (r"^US\.EX\d{5}[CP]\d+x\d$", "雲垂陣", "MES 週權跨式", None),
    (r"^HK\.HSI\d{6}[CP]\d+$", "風揚陣・方向一", "恒指週權 1σ 勒式", None),
    (r"^HK\.HSI\d{4}$", FUTU_TEAM_MANUAL, "大恒指期貨（人手）", None),       # 2026-10-14 使用者：預設歸人手；屬蛇蟠陣要逐張問使用者，答「屬」先喺上面加合約規則
    (r"^US\.EW\d{4}[CP]\d+x\d$", FUTU_TEAM_MANUAL, "標普 E-mini 月底 Put", None),
    (r"^US\.(MES|MNQ)\d{4}$", "龍飛陣", "MNQ／MES 12 個月動量（自動真倉，每隻 1 張）", 1),   # [R264] 使用者 11-09「MNQ／MES 我唔會做，俾龍飛做」（IDEAS #2018，PR #751）；超出 1 張當人手
    (r"^US\.(ES|NQ)\d{4}$", FUTU_TEAM_MANUAL, "美股指數期貨（人手）", None),   # [R239] 10-19 加 MNQ（使用者人手「手痕」）；[R364] 10-31 加 NQ   # 2026-10-14 使用者沽 ES2612 −1 @7,803
    (r"^US\.[A-Z]{1,6}\d{6}[CP]\d+$", "虎翼", "美股個股期權（cash-secured put／covered call）", None),   # [R364] 使用者 10-31「加虎翼入白名單 照虎翼草案」；代碼格式 US.RDDT261127P80000 經富途 VM 核實；期貨期權有 x0 尾唔會撞
    (r"^US\.SPCX$", FUTU_TEAM_GIFT, "SpaceX 碎股（券商送）", None),     # 2026-10-11 使用者確認
    (r"^US\.(SPY|QQQ|DIA|IWM|TLT|HYG|GLD|USO|EWJ|FXI|EWT|INDA|EZU|EWU|EWZ|EWC|AAPL|MSFT|NVDA|GOOGL|AMZN|META|TSLA)$", "龍飛陣", "美股 ETF／個股（AI 自動；真倉產品以 settings.env LONGFEI_REAL_PRODUCTS 為準）", None),   # [R238] 使用者 10-19：龍飛陣全部 23 隻候選一次過歸龍飛陣，之後加減真倉產品只改 settings.env＋更新部機，唔使再改呢度同部署
)

# [R385] 使用者 11-17「加生效日」：每條配對規則由邊日起生效，之前同類持倉歸邊（研究按日分簿用，唔影響現行配對）。
# 日期取自 R 編號註腳；「R151 初版」即 2026-10-11 配對功能上線時已有。
FUTU_TEAM_RULES_SINCE = {
    r"^HK\.MHI\d{6}[CP]\d+$": ("2026-10-11", None, "R151 初版"),
    r"^HK\.MHI\d{4}$": ("2026-10-23", FUTU_TEAM_MANUAL, "R257 使用者方案 a：之前 MHI 期貨歸人手"),
    r"^US\.EX\d{5}[CP]\d+x\d$": ("2026-10-11", None, "R151 初版"),
    r"^HK\.HSI\d{6}[CP]\d+$": ("2026-10-11", None, "R151 初版"),
    r"^HK\.HSI\d{4}$": ("2026-10-14", None, "使用者 10-14 預設人手"),
    r"^US\.EW\d{4}[CP]\d+x\d$": ("2026-10-11", None, "R151 初版"),
    r"^US\.(MES|MNQ)\d{4}$": ("2026-11-09", FUTU_TEAM_MANUAL, "R264 使用者 11-09 交龍飛：之前 MNQ／MES 歸人手"),
    r"^US\.(ES|NQ)\d{4}$": ("2026-10-14", None, "ES 10-14；NQ 10-31（R364）"),
    r"^US\.[A-Z]{1,6}\d{6}[CP]\d+$": ("2026-10-31", FUTU_TEAM_MANUAL, "R364 加虎翼"),
    r"^US\.SPCX$": ("2026-10-11", None, "R151 初版"),
}
FUTU_TEAM_RULES_SINCE[FUTU_TEAM_RULES[-1][0]] = ("2026-10-19", None, "R238 龍飛陣美股 ETF／個股")


def futu_team_on(code, day):
    """[R385] 按日期分簿：code 喺 day（YYYY-MM-DD）屬邊個陣。規則生效日之前用「之前歸邊」（冇記就當人手）。"""
    for pat, team, use, _cap in FUTU_TEAM_RULES:
        if re.match(pat, code):
            since, before, _note = FUTU_TEAM_RULES_SINCE.get(pat, ("2026-10-11", None, ""))
            if day < since:
                return before or FUTU_TEAM_MANUAL
            if team == FUTU_MHI_BY_MONTH:
                return futu_mhi_team(code, date.fromisoformat(day))[0]
            return team
    return FUTU_TEAM_MANUAL
FUTU_TSM_LONG_ONLY_RE = re.compile(r"^US\.(MES|MNQ)\d{4}$")   # [R265] 使用者 11-09 人手沽 MNQ2612 −2：龍飛陣 tsm 只做好，淡倉歸人手
FUTU_ALERT_TEAMS = {"stop:HSI 月跨式": "雲垂陣", "stop:MES 跨式": "雲垂陣", "stop:EW P7750": FUTU_TEAM_MANUAL}


def futu_alert_team(key):
    """警報鍵 → 陣（保證金、硬止損係成個戶口）。"""
    if key in FUTU_ALERT_TEAMS:
        return FUTU_ALERT_TEAMS[key]
    if key.startswith("delta:") and "雲垂" in key:
        return "雲垂陣"
    if key.startswith(("margin", "hard_stop")):
        return "全部陣（同一富途戶口）"
    if key.startswith("rule1:"):                       # [R284] 人手守則①（auto_risk.add_to_loser）
        return FUTU_TEAM_MANUAL
    return "總指揮"


_FUTU_OPT_EXPIRY_RX = re.compile(r"^(?:HK\.(?:HSI|MHI)|US\.[A-Z]{1,6})(\d{2})(\d{2})(\d{2})[CP]\d+$")


def futu_option_expired(code, today):
    """[R366] 有完整到期日（YYMMDD）嘅期權代碼，到期日已過 → True。富途 API 到期後仲會列住舊週權一排（數量照舊），
    策略總表唔再顯示佢哋。到期日當日照顯示（未結算）；期貨期權（US.EW2610P7750x0，得年月）唔判斷。"""
    m = _FUTU_OPT_EXPIRY_RX.match(code or "")
    if not m:
        return False
    try:
        return date(2000 + int(m.group(1)), int(m.group(2)), int(m.group(3))) < today
    except ValueError:
        return False


def futu_team_assign(positions, today=None):
    """富途持倉 → [{team, use, code, name, qty, ...}]。有手數上限嘅規則（例如 MHI 對沖 1 手），超出部分歸使用者人手。"""
    today = today or datetime.now(HK_TZ).date()
    out = []
    for p in positions or []:
        if not isinstance(p, dict):
            continue
        code, qty = _futu_text(p.get("code"), 40), to_float(p.get("qty"))
        if not code or not qty or futu_option_expired(code, today):        # [R366] 已到期期權殘留唔顯示
            continue
        base = {"code": code, "name": _futu_text(p.get("name"), 60), "open_price": to_float(p.get("open_price")),
                "bid": to_float(p.get("bid")), "ask": to_float(p.get("ask")), "last": to_float(p.get("last")),
                "quote_time": _futu_text(p.get("quote_time"), 23), "ccy": "USD" if code.startswith("US.") else "HKD"}
        pl = to_float(p.get("futu_pl"))
        if FUTU_FUTURES_RE.match(code):                                    # [R263] 使用者 11-08「策略總表都改做開倉至今」：期貨唔用富途結算後 pl_val
            own = futu_open_pl(p)
            pl = round(own, 2) if own is not None else pl
        if qty < 0 and FUTU_TSM_LONG_ONLY_RE.match(code):                      # [R265] 龍飛陣 12 個月動量只做好：MNQ／MES 淡倉一定係使用者人手
            out.append({**base, "team": FUTU_TEAM_MANUAL, "use": "美股指數期貨（人手淡倉）", "qty": qty, "futu_pl": pl})
            continue
        for rx, team, use, cap in FUTU_TEAM_RULES:
            if re.match(rx, code):
                if team == FUTU_MHI_BY_MONTH:
                    team, use = futu_mhi_team(code, today)
                    if team == "龍飛陣":
                        cap = FUTU_MHI_LONGFEI_CAP
                take = qty if cap is None else math.copysign(min(abs(qty), cap), qty)
                out.append({**base, "team": team, "use": use, "qty": take,
                            "futu_pl": None if pl is None else round(pl * take / qty, 2)})
                if take != qty:
                    out.append({**base, "team": FUTU_TEAM_MANUAL, "use": f"{use.split(' ')[0]} 期貨即日（超出 {cap:g} 手）",
                                "qty": qty - take, "futu_pl": None if pl is None else round(pl * (qty - take) / qty, 2)})
                break
        else:
            out.append({**base, "team": FUTU_TEAM_UNMATCHED, "use": "—", "qty": qty, "futu_pl": pl})
    return out


def futu_real_view(now=None):
    """[R151] 策略總表用：富途實倉按陣分組＋公開版警報（唔含權益、保證金金額）。"""
    doc = gcs_read_json(FUTU_RISK_FILE, {})
    if not isinstance(doc, dict) or not doc.get("positions"):
        return None
    run_hkt = _futu_text(doc.get("run_hkt"), 19)
    try:
        age = ((now or datetime.now(HK_TZ)) - datetime.strptime(run_hkt[:16], "%Y-%m-%d %H:%M").replace(tzinfo=HK_TZ)).total_seconds() / 60
    except ValueError:
        age = None
    metrics = doc.get("metrics") if isinstance(doc.get("metrics"), dict) else {}
    teams = {name: {"team": name, **meta, "rows": [], "stops": [], "alerts": []} for name, meta in FUTU_TEAMS.items()}
    for r in futu_team_assign(doc.get("positions")):
        teams[r["team"]]["rows"].append(r)
    for name, use in (metrics.get("stop_use") or {}).items():
        t = FUTU_ALERT_TEAMS.get(f"stop:{name}")
        if t in teams and isinstance(use, (int, float)):
            teams[t]["stops"].append({"name": name, "use": round(use, 3)})
    dp = metrics.get("delta_parts") if isinstance(metrics.get("delta_parts"), dict) else {}
    d_net, d_str = dp.get("net_with_hedge"), dp.get("straddle")
    d_first = next(iter((metrics.get("delta") or {}).values()), None)     # 舊版 auto_risk 冇 delta_parts：退而用含對沖淨 Δ
    if d_net is None and isinstance(d_first, (list, tuple)) and d_first:
        d_net = d_first[0]
    band = d_first[1] if isinstance(d_first, (list, tuple)) and len(d_first) > 1 and d_first[1] else 0.5
    if isinstance(d_net, (int, float)):                                        # [R155] 雲垂陣 Δ 預算：界線 ±band
        hedge = d_net - d_str if isinstance(d_str, (int, float)) else None
        teams["雲垂陣"]["delta"] = {"band": band, "net": d_net, "straddle": d_str, "hedge": hedge,
                                    "room_up": band - d_net, "room_down": d_net + band, "hsi_all": dp.get("hsi_all")}
        if hedge is not None:
            for r in teams["雲垂陣"]["rows"]:
                if r["use"] == "MHI 期貨 Δ 對沖":
                    r["use"] = f"MHI 期貨 Δ 對沖 {-abs(hedge) if r['qty'] < 0 else abs(hedge):+.2f}"
    account = []
    for k, v in (doc.get("alerts") or {}).items():
        if k.startswith("margin"):
            continue                                              # 用保證金警報狀態（公開版唔顯示金額）
        if k.startswith("hard_stop"):
            account.append("⛔ 觸及合計權益硬止損")
            continue
        t = futu_alert_team(k)
        (teams[t]["alerts"] if t in teams else account).append(_futu_text(v, 120))
    try:
        ms = gcs_read_json(FUTU_MARGIN_STATE_FILE, {})
    except StorageError:
        ms = {}
    if isinstance(ms, dict) and ms.get("active"):
        account.append("⛔ 戶口保證金危急（可能被追繳）" if ms.get("level") == "critical" else "⚠ 戶口保證金偏緊")
    hk_now = now or datetime.now(HK_TZ)
    wd = hk_now.weekday()                                             # 星期六 06:00 至星期一 06:00 休市，使用者部機唔推
    weekend = (wd == 5 and hk_now.hour >= 6) or wd == 6 or (wd == 0 and hk_now.hour < 6)
    return {"run_hkt": run_hkt, "age_min": None if age is None else round(age), "weekend": weekend,
            "stale": (age is None or age > 60) and not weekend,
            "teams": [t for t in teams.values() if t["rows"] or t["team"] in ("雲垂陣", "風揚陣・方向一")],
            "account_alerts": account}


# =============================================================================
# [R152] 📊 基金報告：富途已實現盈虧（先入先出），由 FUND_REPORT_START 起按產品分月／季／年。
# =============================================================================
FUTU_PNL_FILE = "futu/pnl/latest.json"
FUND_REPORT_START = os.environ.get("FUND_REPORT_START", "2026-09-01")
OPS_REPORTS_PUBLIC_FILE = "ops/reports/public.json"                                # [R174] 週報／月報公開版
FUTU_USD_HKD = float(os.environ.get("FUTU_USD_HKD", "7.8") or 7.8)
FUND_REPORT_SHOW_FLOWS = os.environ.get("FUND_REPORT_SHOW_FLOWS", "0") == "1"   # 資金流水含入／出金金額，預設唔公開
FUTU_DEAL_TZ_HOURS = float(os.environ.get("FUTU_DEAL_TZ_HOURS", "0") or 0)     # [R256] 期貨戶口成交時間本身已係香港時間（10-22 核實：HK 成交 351/353 落喺交易時段；+8 只得 231）


def futu_deal_hkt(d):
    """[R256] 富途成交時間 → 香港時間（naive）。期貨戶口＝香港時間（+FUTU_DEAL_TZ_HOURS，預設 0）；
    證券戶口美股／美股期權＝美東時間，按 America/New_York（含夏令時）轉香港時間。"""
    t = datetime.strptime(str(d["time"])[:19], "%Y-%m-%d %H:%M:%S")
    if "證券" in str(d.get("account") or "") and str(d.get("code") or "").startswith("US."):
        return t.replace(tzinfo=NY_TZ).astimezone(ZoneInfo("Asia/Hong_Kong")).replace(tzinfo=None)
    return t + timedelta(hours=FUTU_DEAL_TZ_HOURS)
FUTU_PRODUCTS = (   # (代碼正則, 產品, 每點價值)
    (r"^HK\.MHI\d{4}$", "MHI 小型恒指期貨", 10),
    (r"^HK\.HSI\d{4}$", "HSI 恒指期貨", 50),
    (r"^HK\.MHI\d{6}[CP]\d+$", "MHI 小型恒指期權", 10),
    (r"^HK\.HSI\d{6}[CP]\d+$", "HSI 恒指期權", 50),
    (r"^US\.EX\d{5}[CP]\d+x\d$", "MES 微型標普週期權", 5),
    (r"^US\.EW\d{4}[CP]\d+x\d$", "ES 標普月底期權", 50),
    (r"^US\.MES\d{4}$", "MES 微型標普期貨", 5),
    (r"^US\.ES\d{4}$", "ES 標普期貨", 50),
    (r"^US\.MNQ\d{4}$", "MNQ 微型納指期貨", 2),
    (r"^US\.NQ\d{4}$", "NQ 納指期貨", 20),
    (r"^US\.[A-Z]+\d{6}[CP]\d+$", "美股期權", 100),
    (r"^US\.[A-Z.]+$", "美股", 1),
    (r"^HK\.\d{5}$", "港股", 1),
)


def futu_product(code):
    for rx, name, mult in FUTU_PRODUCTS:
        if re.match(rx, code or ""):
            return name, mult
    return "其他", 1


def futu_expiry(code):
    """期權到期日（推算）；期貨／股票回傳 None。"""
    m = re.match(r"^HK\.(?:MHI|HSI)(\d{2})(\d{2})(\d{2})[CP]", code or "")
    if m:
        return date(2000 + int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = re.match(r"^US\.EX(\d)(\d{2})(\d{2})[CP]", code or "")             # 第 n 個星期五
    if m:
        d = date(2000 + int(m.group(2)), int(m.group(3)), 1)
        d += timedelta(days=(4 - d.weekday()) % 7)
        return d + timedelta(weeks=int(m.group(1)) - 1)
    m = re.match(r"^US\.EW(\d{2})(\d{2})[CP]", code or "")                 # 月底最後營業日
    if m:
        y, mo = 2000 + int(m.group(1)), int(m.group(2))
        d = date(y + mo // 12, mo % 12 + 1, 1) - timedelta(days=1)
        while d.weekday() >= 5:
            d -= timedelta(days=1)
        return d
    return None


def handle_futu_pnl(payload):
    """權杖已在 _dispatch_post 驗過。存最新一份原始成交（私人 bucket），報告即時計。"""
    deals = [d for d in (payload.get("deals") or [])[:20000] if isinstance(d, dict) and d.get("code")]
    if not deals:
        return jsonify({"status": "error", "message": "futu_pnl: no deals"}), 422
    doc = {k: payload.get(k) for k in ("since", "fetched_hkt", "script_version", "fees", "fee_details", "cash_flows", "positions", "notes")}
    doc.update(deals=deals, received_utc=fmt_utc())
    try:
        gcs_write_text(FUTU_PNL_FILE, json.dumps(doc, ensure_ascii=False, default=str))
    except StorageError as exc:
        log_event(f"⚠️ [基金報告數據寫入失敗] {exc}", severity="ERROR", component="futu_pnl")
        return jsonify({"status": "error", "message": "storage write failed"}), 503
    log_event(f"📊 [基金報告數據] 成交 {len(deals)} 筆（{_futu_text(payload.get('since'), 10)} 起）", component="futu_pnl")
    written = futu_deals_store(doc)                                       # [R172] 每日成交＋FIFO 平倉
    return jsonify({"status": "stored", "deals": len(deals), "daily": written}), 200


# [R172] 每日成交紀錄：由 futu_pnl 原始成交計「當日逐筆成交、按合約彙總、FIFO 平倉」，存 futu/deals/<香港日期>.json。
# 總指揮 16:45／03:15 讀嚟入收市摘要同通報雲垂（雲垂分支 gcp_ib/futu_deals_daily.py 嘅計法，搬到雲端做；本機唔使加程式）。
FUTU_DEALS_DIR = "futu/deals"


def futu_deals_build(doc, day):
    """day（香港日期）當日成交；FIFO 配對涵蓋 doc 內全部成交（since 起），只回報當日發生嘅平倉。未計佣金／費用。"""
    deals = []
    for d in doc.get("deals") or []:
        try:
            t = futu_deal_hkt(d)
        except (KeyError, ValueError, TypeError):
            continue
        q, px = to_float(d.get("qty")), to_float(d.get("price"))
        if not q or px is None:
            continue
        sign = 1 if str(d.get("side", "")).upper() in ("BUY", "BUY_BACK") else -1
        deals.append((t, str(d["code"]), sign, abs(q), px, str(d.get("order_id") or "")))
    deals.sort(key=lambda x: (x[0], x[5]))
    day_deals = [x for x in deals if x[0].date() == day]
    agg = {}
    for t, code, sign, q, px, _ in day_deals:
        a = agg.setdefault(code, {"buy_qty": 0.0, "buy_val": 0.0, "sell_qty": 0.0, "sell_val": 0.0})
        k = "buy" if sign > 0 else "sell"
        a[k + "_qty"] += q
        a[k + "_val"] += q * px
    summary = [{"code": c, "product": futu_product(c)[0],
                "buy_qty": a["buy_qty"], "buy_avg": round(a["buy_val"] / a["buy_qty"], 4) if a["buy_qty"] else None,
                "sell_qty": a["sell_qty"], "sell_avg": round(a["sell_val"] / a["sell_qty"], 4) if a["sell_qty"] else None,
                "net_qty": a["buy_qty"] - a["sell_qty"]} for c, a in sorted(agg.items())]
    lots, closed = {}, []
    for t, code, sign, q, px, _ in deals:
        book = lots.setdefault(code, [])
        while q > 1e-9 and book and book[0][0] == -sign:
            lot = book[0]
            take = min(q, lot[1])
            if t.date() == day:
                pts = (px - lot[2]) * lot[0]                              # 多頭：平價−開價；空頭：開價−平價
                prod, mult = futu_product(code)
                closed.append({"code": code, "product": prod, "close_time_hkt": t.strftime("%Y-%m-%d %H:%M:%S"),
                               "qty": take, "open_price": lot[2], "close_price": px,
                               "side": "平多" if lot[0] > 0 else "平空", "realized_pts": round(pts, 4),
                               "realized_ccy": round(pts * take * mult, 2),
                               "ccy": "USD" if code.startswith("US.") else "HKD"})
            lot[1] -= take
            q -= take
            if lot[1] <= 1e-9:
                book.pop(0)
        if q > 1e-9:
            book.append([sign, q, px])
    return {"date": day.isoformat(), "fetched_hkt": doc.get("fetched_hkt"), "since": doc.get("since"),
            "script_version": doc.get("script_version"), "generated_utc": fmt_utc(),
            "deals": [{"time_hkt": t.strftime("%Y-%m-%d %H:%M:%S"), "code": code, "product": futu_product(code)[0],
                       "side": "買" if sign > 0 else "賣", "qty": q, "price": px, "order_id": oid}
                      for t, code, sign, q, px, oid in day_deals],
            "summary": summary, "closed": closed,
            "note": "成交時間已換算香港時間；已實現盈虧未計佣金／費用；FIFO 按合約配對，涵蓋 since 起全部成交。"}


def futu_deals_store(doc, today=None, days=2):
    """寫最近 days 個香港日期嘅 futu/deals/<日期>.json（夜盤跨日，所以連前一日一齊重算）。回傳寫成功嘅日期。"""
    today = today or datetime.now(HK_TZ).date()
    out = []
    for i in range(days):
        day = today - timedelta(days=i)
        try:
            gcs_write_text(f"{FUTU_DEALS_DIR}/{day.isoformat()}.json",
                           json.dumps(futu_deals_build(doc, day), ensure_ascii=False, default=str))
            out.append(day.isoformat())
        except Exception as exc:                                          # noqa: BLE001  唔好因此令 futu_pnl 失敗
            log_event(f"⚠️ [每日成交紀錄] {day} 寫入失敗：{exc}", severity="WARNING", component="futu_pnl")
    return out


def fund_detailed_stats(rows, start, today):
    """[R214] 詳細統計（港幣，已實現）：每筆平倉（FIFO 每次配對）同每日淨額（扣手續費）。
    Sharpe＝年化（√252）日淨盈虧平均 ÷ 標準差，無風險利率當 0，由 start 到 today 每個工作日（冇成交當 0）；
    比例同本金大細無關。RRR＝平均每筆賺 ÷ 平均每筆蝕（絕對值）。"""
    trades = [e for e in rows if e.get("trade")]
    wins = [e["gross"] for e in trades if e["gross"] > 0]
    losses = [e["gross"] for e in trades if e["gross"] < 0]
    hold = lambda xs: (sum(xs) / len(xs)) if xs else None
    daily = {}
    for e in rows:
        daily[e["date"]] = daily.get(e["date"], 0.0) + e["gross"] - e["fee"]
    days = [v for v in daily.values() if abs(v) > 1e-9]
    wd, ld = [v for v in days if v > 0], [v for v in days if v < 0]
    series, d = [], start
    while d <= today:
        if d.weekday() < 5 or d in daily:
            series.append(daily.get(d, 0.0))
        d += timedelta(days=1)
    sharpe = None
    if len(series) >= 2:
        mu = sum(series) / len(series)
        sd = (sum((x - mu) ** 2 for x in series) / (len(series) - 1)) ** 0.5
        sharpe = round(mu / sd * 252 ** 0.5, 2) if sd > 0 else None
    avg_w, avg_l = (sum(wins) / len(wins) if wins else None), (sum(losses) / len(losses) if losses else None)
    r2 = lambda v: None if v is None else round(v, 2)
    return {"total_pnl": r2(sum(e["gross"] - e["fee"] for e in rows)), "commissions": r2(sum(e["fee"] for e in rows)),
            "trades": len(trades), "wins": len(wins), "losses": len(losses),
            "win_rate": round(len(wins) / len(trades) * 100, 1) if trades else None,
            "largest_profit": r2(max(wins) if wins else None), "largest_loss": r2(min(losses) if losses else None),
            "avg_win": r2(avg_w), "avg_loss": r2(avg_l),
            "rrr": round(avg_w / abs(avg_l), 2) if avg_w and avg_l else None,
            "profit_factor": round(sum(wins) / abs(sum(losses)), 2) if wins and losses else None,
            "avg_hold_win_s": hold([e["hold_s"] for e in trades if e["gross"] > 0 and "hold_s" in e]),
            "avg_hold_loss_s": hold([e["hold_s"] for e in trades if e["gross"] < 0 and "hold_s" in e]),
            "trading_days": len(days), "winning_days": len(wd), "losing_days": len(ld),
            "avg_daily": r2(sum(days) / len(days) if days else None),
            "avg_win_day": r2(sum(wd) / len(wd) if wd else None), "avg_loss_day": r2(sum(ld) / len(ld) if ld else None),
            "best_day": r2(max(wd) if wd else None), "worst_day": r2(min(ld) if ld else None),
            "sharpe": sharpe, "sharpe_days": len(series)}


def futu_pnl_report(doc, start=None, today=None):
    """先入先出計每個合約嘅已實現盈虧；回傳按產品 × 月／季／年嘅毛利、手續費、淨額（港幣）。"""
    start = date.fromisoformat(start or FUND_REPORT_START)
    today = today or datetime.now(HK_TZ).date()
    fx = lambda ccy: FUTU_USD_HKD if ccy == "USD" else 1.0
    events, warnings = [], []
    open_now = {p.get("code"): to_float(p.get("qty")) for p in doc.get("positions") or [] if isinstance(p, dict)}
    deals = []
    for d in doc.get("deals") or []:
        try:
            t = futu_deal_hkt(d)
        except (KeyError, ValueError):
            continue
        q, px = to_float(d.get("qty")), to_float(d.get("price"))
        if not q or px is None:
            continue
        sign = 1 if str(d.get("side", "")).upper() in ("BUY", "BUY_BACK") else -1
        deals.append((t, d["code"], sign * q, px, str(d.get("order_id"))))
    deals.sort()
    fees = doc.get("fees") or {}
    fee_det = doc.get("fee_details") or {}                              # [R262] 每張單收費明細（部機 R375 起）
    fee_seen = set()
    lots = {}
    last_deal = {}
    for t, code, q, px, oid in deals:
        last_deal[code] = t.date()
        prod, mult = futu_product(code)
        ccy = "USD" if code.startswith("US.") else "HKD"
        if oid not in fee_seen and to_float(fees.get(oid)):
            fee_seen.add(oid)
            events.append({"date": t.date(), "code": code, "product": prod, "gross": 0.0, "fee": to_float(fees[oid]) * fx(ccy),
                           "hkt": t.strftime("%Y-%m-%d %H:%M"),
                           "fee_items": futu_fee_items(fee_det.get(oid), to_float(fees[oid]), fx(ccy))})
        book = lots.setdefault(code, [])
        while q and book and (book[0][0] > 0) != (q > 0):
            lq, lp, lt = book[0]
            take = min(abs(q), abs(lq))
            pnl = (px - lp) * take * mult * (1 if lq > 0 else -1)
            events.append({"date": t.date(), "code": code, "product": prod, "gross": pnl * fx(ccy), "fee": 0.0,
                           "trade": True, "hold_s": (t - lt).total_seconds(),        # [R214] 詳細統計用
                           "hkt": t.strftime("%Y-%m-%d %H:%M")})
            lq = lq - take if lq > 0 else lq + take
            q = q + take if q < 0 else q - take
            if lq:
                book[0] = (lq, lp, lt)
            else:
                book.pop(0)
        if q:
            book.append((q, px, t))
    for code, book in lots.items():
        net = sum(lq for lq, _, _ in book)
        if not net:
            continue
        held = open_now.get(code)
        exp = futu_expiry(code)
        if held is not None and abs(held - net) < 1e-9:
            continue                                                  # 仲持有，未實現
        if exp and exp < today and held is None:
            prod, mult = futu_product(code)
            ccy = "USD" if code.startswith("US.") else "HKD"
            pnl = sum(-lp * lq * mult for lq, lp, _ in book)          # 當到期歸零（價外）
            events.append({"date": exp, "code": code, "product": prod, "gross": pnl * fx(ccy), "fee": 0.0, "expiry": True,
                           "trade": True, "hkt": futu_expiry_hkt(code, exp)})
            warnings.append(f"{code}：冇平倉成交，當 {exp} 到期歸零計（{pnl * fx(ccy):+,.0f} 港幣）；如到期價內請核對結算價")
        else:
            if last_deal.get(code) and last_deal[code] < start:
                warnings.append(f"{code}：數據起始日之前已有倉，盈虧未必準；成交全部喺 {start} 之前，唔影響報告期")
            else:
                warnings.append(f"{code}：成交推算淨倉 {net:+g}，富途現有持倉 {held if held is not None else 0:+g}，"
                                "唔夾（可能起始日之前已有倉）；呢個合約嘅盈虧未必準")
    # [R261] 使用者 11-07「富途你看看資金明細」：港期權到期冇平倉成交，富途會喺到期日記「现金交割」（期貨戶口），
    #   金額＝嗰日到期嘅期權實際盈虧（價外＝收返權利金；價內＝權利金 − 內在值）。有就用佢取代「當到期歸零」嘅估算。
    settle = {}
    for f in doc.get("cash_flows") or []:
        if (isinstance(f, dict) and str(f.get("type")) in ("现金交割", "現金交割") and "期貨" in str(f.get("account", ""))
                and str(f.get("ccy") or "HKD").upper() == "HKD"):
            settle[str(f.get("date"))[:10]] = settle.get(str(f.get("date"))[:10], 0.0) + (to_float(f.get("amount")) or 0.0)
    for d_, amt in settle.items():
        legs = [e for e in events if e.get("expiry") and str(e["date"]) == d_ and not e["code"].startswith("US.")]
        if not legs:
            continue
        est = sum(e["gross"] for e in legs)
        for e in legs:
            events.remove(e)
        events.append({"date": legs[0]["date"], "code": "＋".join(e["code"] for e in legs), "product": legs[0]["product"],
                       "gross": amt, "fee": 0.0, "expiry": True, "trade": True, "hkt": f"{d_} 16:30"})
        warnings.append(f"{d_} 到期期權用富途「现金交割」{amt:+,.0f} 港幣計（之前當歸零估 {est:+,.0f}）")
        warnings[:] = [w for w in warnings if not (d_ in w and "當" in w and "到期歸零計" in w)]
    rows = [e for e in events if e["date"] >= start]
    period = {"month": lambda d: d.strftime("%Y-%m"), "quarter": lambda d: f"{d.year}Q{(d.month - 1) // 3 + 1}",
              "year": lambda d: str(d.year)}
    out = {}
    for name, key in period.items():
        tab = {}
        for e in rows:
            k = key(e["date"])
            for prod in (e["product"], "合計"):
                c = tab.setdefault(k, {}).setdefault(prod, {"gross": 0.0, "fee": 0.0, "net": 0.0, "n": 0, "win": 0})
                c["gross"] += e["gross"]
                c["fee"] += e["fee"]
                c["net"] += e["gross"] - e["fee"]
                c["n"] += 1 if e["gross"] else 0
                c["win"] += 1 if e["gross"] > 0 else 0                    # [R207] 勝率用
        out[name] = {k: {p: {m: round(v, 2) if m not in ("n", "win") else v for m, v in c.items()} for p, c in sorted(v.items())}
                     for k, v in sorted(tab.items())}
    flows = {}
    for f in doc.get("cash_flows") or []:
        if not isinstance(f, dict) or not str(f.get("date", ""))[:7] or str(f.get("date")) < str(start):
            continue
        amt = to_float(f.get("amount")) or 0.0
        amt = -abs(amt) if "OUT" in str(f.get("dir", "")).upper() else amt
        k = (str(f["date"])[:7], f"{f.get('type')}（{f.get('ccy')}）")
        flows[k] = flows.get(k, 0.0) + amt
    products = sorted({e["product"] for e in rows})
    stats = fund_detailed_stats(rows, start, today)
    daily = {}                                                          # [R259] 二次校對：每日已實現淨額（只計期貨戶口產品）
    for e in rows:
        if e["product"] in FUND_SEC_PRODUCTS:
            continue
        k = e.get("hkt") or f"{e['date']} 00:00"                        # 有成交時間用時間（同 17:20 對帳快照對齊）
        daily[k] = daily.get(k, 0.0) + e["gross"] - e["fee"]
    flows_daily = {}                                                    # 只計期貨戶口外部出入金（资金调拨）；「其他」係權利金／結算，唔當出入金
    for f in doc.get("cash_flows") or []:
        if (not isinstance(f, dict) or not str(f.get("date", ""))[:10] or "期貨" not in str(f.get("account", ""))
                or str(f.get("type")) not in ("资金调拨", "資金調撥")):
            continue
        amt = to_float(f.get("amount")) or 0.0
        amt = -abs(amt) if "OUT" in str(f.get("dir", "")).upper() else amt
        amt *= fx(str(f.get("ccy") or "HKD").upper())
        flows_daily[str(f["date"])[:10]] = flows_daily.get(str(f["date"])[:10], 0.0) + amt
    return {"status": "ok", "start": str(start), "fetched_hkt": doc.get("fetched_hkt"), "since": doc.get("since"),
            "deals": len(deals), "products": products, "fx_usd_hkd": FUTU_USD_HKD, "periods": out, "stats": stats,
            "cash_flows": [{"month": m, "type": t, "amount": round(v, 2)} for (m, t), v in sorted(flows.items())]
            if FUND_REPORT_SHOW_FLOWS else [],
            "warnings": warnings + [str(n) for n in doc.get("notes") or []],
            "daily_realized": {k: round(v, 2) for k, v in sorted(daily.items())},
            "daily_flows": {k: round(v, 2) for k, v in sorted(flows_daily.items())},
            "ledger_events": fund_ledger_events(rows),
            "fee_table": fund_fee_table(rows, fund_ledger_flows(doc.get("cash_flows") or [], start)),
            "ledger_flows": fund_ledger_flows(doc.get("cash_flows") or [], start),
            "ledger_fetched_hkt": doc.get("fetched_hkt")}


FUTU_FEE_S2T = str.maketrans("费证监会财税结汇规务计价单买卖换处杂级际货权场记关资银额续台说调拨类别项征",
                             "費證監會財稅結匯規務計價單買賣換處雜級際貨權場記關資銀額續台說調撥類別項徵")


def futu_fee_items(details, total, fx):
    """[R262] 使用者 11-07「所有費用仔細分類」：富途 order_fee_query 嘅 fee_details [(項目, 金額)] → [(項目（繁體）, 港幣)]。
    明細加埋同總額唔夾（或者冇明細，即部機未升 R375）就將差額記「手續費（未分類）」，總數一定等於 fee_amount。"""
    out, s = [], 0.0
    for it in details or []:
        if isinstance(it, (list, tuple)) and len(it) == 2 and to_float(it[1]):
            name = str(it[0]).strip().translate(FUTU_FEE_S2T) or "其他收費"
            out.append((name, to_float(it[1]) * fx))
            s += to_float(it[1])
    rest = (to_float(total) or 0.0) - s
    if abs(rest) >= 0.005:
        out.append(("手續費（未分類）", rest * fx))
    return out


def fund_ledger_events(rows):
    """[R262] 傳票用：每筆平倉／到期記「交易毛利：產品」，每張單收費按項目記「手續費：項目」（負數＝支出）。"""
    out = []
    for e in rows:
        t = e.get("hkt") or f"{e['date']} 00:00"
        if e["gross"]:
            out.append((t, f"交易毛利：{e['product']}", round(e["gross"], 2)))
        for name, v in e.get("fee_items") or ([("手續費（未分類）", e["fee"])] if e.get("fee") else []):
            out.append((t, f"手續費：{name}", round(-v, 2)))
    return out


FUND_NONTRADE_FEES = ("利息", "借貸費", "行情卡費", "換匯差")


def fund_fee_table(rows, flows):
    """[R262] 費用分類：{"month": {月: {項目: 港幣}}, "product": {產品: {項目: 港幣}}}；支出記正數。
    交易費用（每張單收費明細）＋非交易費用（資金明細：利息、借貸費、行情卡費、換匯差）。"""
    by_m, by_p = {}, {}
    for e in rows:
        m = str(e["date"])[:7]
        for name, v in e.get("fee_items") or ([("手續費（未分類）", e["fee"])] if e.get("fee") else []):
            by_m.setdefault(m, {})[name] = by_m.get(m, {}).get(name, 0.0) + v
            by_p.setdefault(e["product"], {})[name] = by_p.get(e["product"], {}).get(name, 0.0) + v
    for t, k, v in flows:
        if k in FUND_NONTRADE_FEES:
            m = str(t)[:7]
            by_m.setdefault(m, {})[k] = by_m.get(m, {}).get(k, 0.0) - v
    rnd = lambda d: {k: {kk: round(vv, 2) for kk, vv in v.items() if abs(vv) >= 0.005} for k, v in sorted(d.items())}
    return {"month": rnd(by_m), "product": rnd(by_p)}


def fund_fee_html(ft, n):
    if not ft or not ft.get("month"):
        return ""
    months = list(ft["month"])
    cats = {}
    for v in ft["month"].values():
        for k, x in v.items():
            cats[k] = cats.get(k, 0.0) + x
    trade = sorted([k for k in cats if k not in FUND_NONTRADE_FEES], key=lambda k: -cats[k])
    non = [k for k in FUND_NONTRADE_FEES if k in cats]
    a = lambda v: f"{v:,.0f}" if abs(v) >= 0.5 else f"{v:,.2f}"            # 使用者 11-07：費用表唔好 + 號
    cell = lambda v: f"<td style='text-align:right'>{a(v) if abs(v) >= 0.005 else '—'}</td>"

    def row(label, f, bold=False):
        vals = [f(m) for m in months]
        b = (lambda x: f"<b>{x}</b>") if bold else (lambda x: x)
        return (f"<tr><td>{b(esc(label))}</td>" + "".join(cell(v) for v in vals) + cell(sum(vals)) + "</tr>")

    g = lambda ks: (lambda m: sum(ft["month"][m].get(k, 0.0) for k in ks))
    trs = "".join(row(k, g([k])) for k in trade) + row("交易費用小計", g(trade), True)
    trs += "".join(row(k, g([k])) for k in non) + (row("非交易費用小計", g(non), True) if non else "")
    trs += row("全部費用", g(trade + non), True)
    h = ("<div class='section'><b>💸 費用分類（港幣，支出記正數）</b><div class='scroll'><table>"
         "<tr><th>項目</th>" + "".join(f"<th>{esc(m)}</th>" for m in months) + "<th>合計</th></tr>" + trs + "</table></div>")
    prods = ft.get("product") or {}
    if prods:
        pc = sorted({k for v in prods.values() for k in v}, key=lambda k: -cats.get(k, 0.0))
        trs = "".join(f"<tr><td>{esc(p)}</td>" + "".join(cell(v.get(k, 0.0)) for k in pc) + cell(sum(v.values())) + "</tr>"
                      for p, v in sorted(prods.items(), key=lambda kv: -sum(kv[1].values())))
        h += ("<p style='margin-top:10px'><b>按產品（交易費用，報告期合計）</b></p><div class='scroll'><table>"
              "<tr><th>產品</th>" + "".join(f"<th>{esc(k)}</th>" for k in pc) + "<th>合計</th></tr>" + trs + "</table></div>")
    h += ("<p class='muted' style='font-size:12px'>交易費用＝富途每張單收費明細（佣金、平台使用費、交易所費、結算費、徵費、印花稅等，"
          "項目名照富途）；「手續費（未分類）」＝部機未升 R375 之前嘅單冇明細，或者明細加埋同總額有差。"
          "非交易費用＝富途資金明細：利息（孖展／期貨戶口借款）、借貸費（沽空借貨）、行情卡費、換匯差。美元按 "
          f"{FUTU_USD_HKD} 折算。</p></div>")
    return h


def futu_expiry_hkt(code, exp):
    """[R262] 期權到期結算時間（香港時間字串）：港期權＝到期日 16:30；美期權＝美東到期日 16:00 轉香港時間。"""
    if str(code).startswith("US."):
        t = datetime.combine(exp, datetime.min.time()).replace(hour=16, tzinfo=NY_TZ).astimezone(ZoneInfo("Asia/Hong_Kong"))
        return t.strftime("%Y-%m-%d %H:%M")
    return f"{exp} 16:30"


def fund_ledger_flows(cash_flows, start):
    """[R262] 複式記帳：富途資金明細 → 非交易科目（出入金、內部調撥、利息、費用、卡券、換匯）。
    交易現金（期貨每日結算、權利金、股票交收、现金交割）唔入呢度，已經喺已實現／未實現入帳。
    出入金＝證券戶口港幣「其他」、冇備註、整百金額（外部轉入／轉出）；時間當清算日 12:00（開市前分界之間）。"""
    out = []
    for f in cash_flows:
        if not isinstance(f, dict) or not str(f.get("date", ""))[:10] or str(f.get("date"))[:10] < str(start):
            continue
        amt = to_float(f.get("amount")) or 0.0
        amt = -abs(amt) if "OUT" in str(f.get("dir", "")).upper() else amt
        ccy = str(f.get("ccy") or "HKD").upper()
        hkd = amt * (FUTU_USD_HKD if ccy == "USD" else 1.0)
        typ, rmk, acc = str(f.get("type") or ""), str(f.get("remark") or ""), str(f.get("account") or "")
        if typ in ("资金调拨", "資金調撥"):
            k = "內部調撥（證券⇄期貨）"
        elif rmk.startswith("Interest"):
            k = "利息"
        elif rmk.startswith("Loan Fee"):
            k = "借貸費"
        elif typ in ("购买行情卡", "購買行情卡"):
            k = "行情卡費"
        elif typ in ("卡券",):
            k = "卡券（現金券）"
        elif typ in ("自动换汇", "自動換匯"):
            k = "換匯差"
        elif typ == "其他" and "證券" in acc and ccy == "HKD" and not rmk and amt and abs(amt) % 100 == 0:
            k = "外部入金" if amt > 0 else "外部出金"
        else:
            continue
        out.append((f"{str(f['date'])[:10]} 12:00", k, round(hkd, 2)))
    return out


FUND_REPORT_CAPITAL_HKD = float(os.environ.get("FUND_REPORT_CAPITAL_HKD", "0") or 0)  # [R207] 回報率本金；0＝用富途期貨戶口現時權益


FUND_SEC_PRODUCTS = ("美股", "美股期權", "港股")                      # [R214] 富途證券戶口嘅產品；其餘係期貨戶口


def fund_by_account(by_product):
    """[R214] {產品: 港幣} → {"期貨戶口": x, "證券戶口": y}。"""
    out = {"期貨戶口": 0.0, "證券戶口": 0.0}
    for prod, v in (by_product or {}).items():
        out["證券戶口" if prod in FUND_SEC_PRODUCTS else "期貨戶口"] += v or 0.0
    return {k: round(v, 2) for k, v in out.items()}


def futu_is_gift(code):
    """[R259] 使用者 11-07「我沒有美股」：券商贈送碎股（例如 US.SPCX）唔計入基金報告未實現同二次校對。"""
    return any(team == FUTU_TEAM_GIFT and re.match(rx, code or "") for rx, team, _u, _m in FUTU_TEAM_RULES)


FUTU_FUTURES_RE = re.compile(r"^(HK\.[A-Z]{2,4}\d{4}|US\.[A-Z]{1,4}\d{4})$")


def futu_open_pl(p):
    """[R260] 開倉至今未實現（原幣）：（最後成交價，冇就中間價 − 開倉價）× 張數 × 每點價值；計唔到回 None。
    使用者 11-07：HSI2611 −1 @24,520 沽、現價 24,647 → −6,350；富途期貨 pl_val（−4,000）係上次結算後，唔係開倉至今。"""
    code = str(p.get("code") or "")
    _, mult = futu_product(code)
    qty, op = to_float(p.get("qty")), to_float(p.get("open_price"))
    bid, ask, last = (to_float(p.get(k)) for k in ("bid", "ask", "last"))
    mark = to_float(p.get("nominal_price")) or last or ((bid + ask) / 2 if bid and ask else None)
    if None in (qty, op, mark):
        return None
    return (mark - op) * qty * mult


def fund_unrealized(risk_doc):
    """[R207] 未實現盈虧：讀 futu/risk/latest.json 每個持倉富途自己計嘅 pl_val（futu_pl，原幣），美元折港幣，按產品加總。
    富途冇俾 pl_val 就用（現價 − 開倉價）× 張數 × 每點價值。讀唔到回 None。"""
    if not isinstance(risk_doc, dict) or not isinstance(risk_doc.get("positions"), list):
        return None
    by, n, missing = {}, 0, []
    try:                                                   # 以快照時間判斷到期（舊快照唔會因為今日日期而剔走當時仲有效嘅倉）
        today = datetime.strptime(str(risk_doc.get("run_hkt"))[:10], "%Y-%m-%d").date()
    except ValueError:
        today = datetime.now(HK_TZ).date()
    for p in risk_doc["positions"]:
        if not isinstance(p, dict) or not p.get("code"):
            continue
        code = str(p["code"])
        if futu_option_expired(code, today) or futu_is_gift(code):   # [R258] 已到期週權殘留；[R259] 券商贈送碎股 → 剔走
            continue
        prod, mult = futu_product(code)
        pl = to_float(p.get("futu_pl"))
        if pl is None or FUTU_FUTURES_RE.match(code):              # [R260] 期貨一律用開倉至今（富途期貨 pl_val 係上次結算後）
            own = futu_open_pl(p)
            if own is not None:
                pl = own
            elif pl is None:
                missing.append(code)
                continue
        pl *= FUTU_USD_HKD if code.startswith("US.") else 1.0
        by[prod] = by.get(prod, 0.0) + pl
        n += 1
    return {"asof": risk_doc.get("run_hkt"), "total": round(sum(by.values()), 2), "positions": n,
            "by_product": {k: round(v, 2) for k, v in sorted(by.items())}, "missing": missing,
            "by_account": fund_by_account(by),
            "futu_equity": (to_float((risk_doc.get("metrics") or {}).get("futu_equity")) or 0.0)
                           + (to_float(((risk_doc.get("metrics") or {}).get("sec") or {}).get("equity")) or 0.0) or None}


FUND_XCHECK_UNREAL_TOL = 500.0          # [R259] 未實現二次校對：每個持倉相差 > max(500, 2%) 港幣就標 ⚠
FUND_XCHECK_EQ_TOL = 2000.0             # [R259] 權益恆等式：殘差 > max(2,000, 0.5% 權益) 港幣就標 ⚠


def fund_crosscheck(risk_doc, r, daily_csv_text):
    """[R259] 使用者 11-07：「基金報告未實現盈虧要二次校對富途；已實現如何二次對」。
    ① 未實現：每個持倉富途自己計（futu_pl）對我哋自己計（(中間價或最後價 − 開倉價) × 張數 × 每點價值）。
    ② 已實現：權益恆等式（逐日損益帳 ops/books/pnl_daily.csv）：
       富途權益變化 −（未實現變化 ＋ 已實現淨額 ＋ 出入金）＝ 殘差；殘差大即係有一筆計漏或計錯。權益本身唔顯示（唔公開）。"""
    out = {"unreal": None, "equity": [],
           "acc": ((risk_doc or {}).get("metrics") or {}).get("futu_acc_pl") if isinstance(risk_doc, dict) else None}
    if isinstance(risk_doc, dict) and isinstance(risk_doc.get("positions"), list):
        try:
            snap = datetime.strptime(str(risk_doc.get("run_hkt"))[:10], "%Y-%m-%d").date()
        except ValueError:
            snap = datetime.now(HK_TZ).date()
        rows, tf, to, bad = [], 0.0, 0.0, 0
        for p in risk_doc["positions"]:
            if (not isinstance(p, dict) or not p.get("code") or futu_option_expired(str(p["code"]), snap)
                    or futu_is_gift(str(p["code"]))):
                continue
            code = str(p["code"])
            _, mult = futu_product(code)
            fx = FUTU_USD_HKD if code.startswith("US.") else 1.0
            o = futu_open_pl(p)
            own = o * fx if o is not None else None
            fp = to_float(p.get("futu_pl"))
            futu = fp * fx if fp is not None else None
            diff = futu - own if futu is not None and own is not None else None
            fut = bool(FUTU_FUTURES_RE.match(code))                        # [R260] 期貨：富途 pl_val 係上次結算後，口徑唔同，唔標 ⚠
            flag = (not fut) and diff is not None and abs(diff) > max(FUND_XCHECK_UNREAL_TOL, 0.02 * abs(futu))
            bad += 1 if flag or own is None or (futu is None and not fut) else 0
            tf += futu or 0.0
            to += own or 0.0
            rows.append({"code": code, "futures": fut, "futu": None if futu is None else round(futu, 2),
                         "own": None if own is None else round(own, 2), "diff": None if diff is None else round(diff, 2),
                         "flag": bool(flag)})
        out["unreal"] = {"asof": risk_doc.get("run_hkt"), "rows": rows, "futu_total": round(tf, 2), "own_total": round(to, 2),
                         "flags": bad}
    daily, flows = (r or {}).get("daily_realized") or {}, (r or {}).get("daily_flows") or {}
    recs = []
    for line in csv.DictReader(io.StringIO(daily_csv_text or "")):
        eq, un = to_float(line.get("futu_equity")), to_float(line.get("unrealized_total"))
        if line.get("date") and eq is not None and un is not None:
            recs.append((line.get("run_hkt") or f"{line['date']} 17:20", line["date"], eq, un))
    recs.sort()
    cum = 0.0
    for (t0, d0, e0, u0), (t1, d1, e1, u1) in zip(recs, recs[1:]):
        realized = sum(v for k, v in daily.items() if t0 < k <= t1)          # 兩次快照之間嘅已實現（按成交時間）
        flow = sum(v for k, v in flows.items() if d0 < k <= d1)
        res = (e1 - e0) - (u1 - u0) - realized - flow
        cum += res
        out["equity"].append({"date": d1, "realized": round(realized, 2), "flow": round(flow, 2), "residual": round(res, 2),
                              "flag": abs(res) > max(FUND_XCHECK_EQ_TOL, 0.005 * abs(e1))})
    out["equity"] = out["equity"][-10:]
    out["equity_cum"] = round(sum(e["residual"] for e in out["equity"]), 2)
    return out


def fund_crosscheck_html(x, n):
    if not x:
        return ""
    h = "<div class='section'><b>🔍 二次校對</b>"
    u = x.get("unreal")
    if u and u["rows"]:
        trs = "".join(f"<tr><td>{esc(q['code'])}{'（期貨：富途係結算後）' if q.get('futures') else ''}</td>"
                      f"<td>{n(q['futu']) if q['futu'] is not None else '—'}</td>"
                      f"<td>{n(q['own']) if q['own'] is not None else '—'}</td>"
                      f"<td>{'⚠️ ' if q['flag'] else ''}{n(q['diff']) if q['diff'] is not None else '—'}</td></tr>" for q in u["rows"])
        verdict = "，✅ 一致" if not u["flags"] else f"，⚠️ {u['flags']} 項要核對"
        h += (f"<p>① 未實現盈虧（富途快照 {esc(str(u['asof'] or '—'))} HKT）：富途計 {n(u['futu_total'])}，我哋自己計 {n(u['own_total'])}"
              f"{verdict}</p>"
              "<div class='scroll'><table><tr><th>合約</th><th>富途計</th><th>自己計</th><th>相差</th></tr>"
              f"{trs}</table></div>"
              "<p class='muted' style='font-size:12px'>自己計＝開倉至今（最後成交價，冇就中間價 − 開倉價）× 張數 × 每點價值，美元 × 7.8；上面「未實現（按產品）」期貨用自己計；富途期貨 pl_val 只計上次結算後，所以期貨行唔標 ⚠；"
              "每項相差超過 500 港幣或 2% 就標 ⚠️。期貨開倉價如果係富途攤薄成本，可能同富途計法唔同。</p>")
    acc = x.get("acc") or {}
    if acc:
        trs = "".join(f"<tr><td>{esc(k)}</td><td>{esc(str(v.get('currency') or ''))}</td>"
                      f"<td>{n(v['unrealized_pl']) if v.get('unrealized_pl') is not None else '—'}</td>"
                      f"<td>{n(v['realized_pl']) if v.get('realized_pl') is not None else '—'}</td></tr>" for k, v in acc.items())
        h += ("<p>③ 富途戶口自己報嘅數（原幣）</p><div class='scroll'><table><tr><th>戶口</th><th>幣</th><th>未實現</th><th>已實現</th></tr>"
              f"{trs}</table></div><p class='muted' style='font-size:12px'>富途期貨戶口「未實現」只計上次結算之後，同上面開倉至今唔同口徑；"
              "主要用嚟同富途 App 戶口頁對。</p>")
    eq = x.get("equity") or []
    if eq:
        trs = "".join(f"<tr><td>{esc(e['date'])}</td><td>{n(e['realized'])}</td><td>{n(e['flow'])}</td>"
                      f"<td>{'⚠️ ' if e['flag'] else '✅ '}{n(e['residual'])}</td></tr>" for e in eq)
        bad = sum(1 for e in eq if e["flag"])
        h += (f"<p>② 舊方法（17:20 對帳快照，最近 {len(eq)} 日）：{'✅ 全部平衡' if not bad else f'⚠️ {bad} 日唔平衡'}；"
              f"累計殘差 {n(x.get('equity_cum') or 0)}</p>"
              "<div class='scroll'><table><tr><th>日期</th><th>已實現淨額</th><th>出入金</th><th>殘差</th></tr>"
              f"{trs}</table></div>"
              "<p class='muted' style='font-size:12px'>⚠️ 舊方法嘅未實現取自 17:20 快照總數，混咗已到期週權殘留（例如 11-07 快照嘅到期週權殘留，"
              "盈虧其實已經喺「现金交割」入帳）同期貨「上次結算後」口徑，所以殘差唔會歸零；以上面 📒 複式記帳為準。"
              "殘差＝富途權益變化 −（未實現變化 ＋ 已實現淨額 ＋ 出入金）；"
              "超過 2,000 港幣或權益 0.5% 標 ⚠️（可能係漏咗成交、手續費、利息、出入金、到期期權結算或者快照時間差）。按兩次 17:20 對帳快照之間嘅成交時間計；權益本身唔公開。"
              "另外可以每月同富途月結單「已實現盈虧」人手對一次。</p>")
    return h + "</div>"



FUTU_LEDGER_MARKS_FILE = "ops/books/ledger_marks.json"   # [R262] 複式記帳分界快照（每日美期收市後、港股開市前一份）
FUND_LEDGER_TOL = 300.0                            # 暫記（未解釋）超過 max(300, 權益 0.05%) 港幣就標 ⚠


def futu_ledger_slot(run_hkt):
    """[R262] 使用者 11-07「快照加一個，美期收市後、開市前」：美東 17:00–17:59（CME 每日停市）＝香港冬令 06:00–06:59、
    夏令 05:00–05:59；港期夜市 03:00 收、日市 09:15 開，所以呢段時間全部市場都停。喺呢段時間就回傳香港日期，否則 None。"""
    try:
        t = datetime.strptime(str(run_hkt)[:16], "%Y-%m-%d %H:%M").replace(tzinfo=ZoneInfo("Asia/Hong_Kong"))
    except ValueError:
        return None
    return t.strftime("%Y-%m-%d") if t.astimezone(NY_TZ).hour == 17 else None


def futu_ledger_mark(doc):
    """[R262] 由富途快照整一份分界：權益（期貨＋證券）、乾淨未實現（開倉至今、剔走到期殘留同贈股）、贈股市值變化。"""
    un = fund_unrealized(doc)
    if not un or un.get("futu_equity") is None:
        return None
    gift = 0.0
    for p in doc.get("positions") or []:
        if isinstance(p, dict) and futu_is_gift(str(p.get("code") or "")):
            o = futu_open_pl(p)
            gift += (o or 0.0) * (FUTU_USD_HKD if str(p.get("code")).startswith("US.") else 1.0)
    return {"run_hkt": doc.get("run_hkt"), "equity": round(un["futu_equity"], 2), "unrealized": un["total"],
            "by_product": un["by_product"], "gift": round(gift, 2)}


def futu_ledger_store(doc):
    """[R262] 喺分界時段收到嘅第一份快照記入 ops/books/ledger_marks.json（同一日只記一次）。失敗唔影響主流程。"""
    day = futu_ledger_slot(doc.get("run_hkt"))
    mark = futu_ledger_mark(doc) if day else None
    if not mark:
        return False

    def mutate(existing):
        rows = [r for r in (existing if isinstance(existing, list) else []) if isinstance(r, dict)]
        if any(str(r.get("run_hkt", ""))[:10] == day for r in rows):
            return None, False
        return sorted(rows + [mark], key=lambda r: str(r.get("run_hkt"))), True

    return gcs_update(FUTU_LEDGER_MARKS_FILE, mutate, default_factory=list)


def fund_ledger(marks, r):
    """[R262] 使用者 11-07「累計殘差要 0，用 double entry，記埋出入金，放網頁」。
    每兩個分界之間開一張傳票：借＝富途權益（證券＋期貨）變化；貸＝出入金＋內部調撥＋已實現（按產品，已扣手續費）
    ＋未實現變化＋贈股市值變化＋利息／費用／卡券／換匯；兩邊差額記「暫記（未解釋）」，應該係 0。
    分界之後嘅成交數據未推上嚟（futu/pnl 抓取時間早過分界）就標「待補數據」，唔計殘差。"""
    marks = sorted([m for m in marks or [] if isinstance(m, dict) and m.get("equity") is not None],
                   key=lambda m: str(m.get("run_hkt")))
    ev, fl = (r or {}).get("ledger_events") or [], (r or {}).get("ledger_flows") or []
    fetched = str((r or {}).get("ledger_fetched_hkt") or "")
    out = []
    for m0, m1 in zip(marks, marks[1:]):
        t0, t1 = str(m0["run_hkt"])[:16], str(m1["run_hkt"])[:16]
        lines = {}
        for t, k, v in ev:
            if t0 < str(t)[:16] <= t1:
                lines[k] = lines.get(k, 0.0) + v
        for t, k, v in fl:
            if t0 < str(t)[:16] <= t1:
                lines[k] = lines.get(k, 0.0) + v
        lines["未實現變化（開倉至今）"] = (m1.get("unrealized") or 0.0) - (m0.get("unrealized") or 0.0)
        g = (m1.get("gift") or 0.0) - (m0.get("gift") or 0.0)
        if g:
            lines["券商贈股市值變化"] = g
        lines = {k: round(v, 2) for k, v in lines.items() if abs(v) >= 0.005}
        d_eq = round(m1["equity"] - m0["equity"], 2)
        sus = round(d_eq - sum(lines.values()), 2)
        pending = fetched[:16] < t1
        out.append({"from": t0, "to": t1, "equity_change": d_eq, "lines": lines, "suspense": sus, "pending": pending,
                    "flag": (not pending) and abs(sus) > max(FUND_LEDGER_TOL, 0.0005 * abs(m1["equity"]))})
    done = [x for x in out if not x["pending"]]
    tot = {}
    for x in done:
        for k, v in x["lines"].items():
            tot[k] = round(tot.get(k, 0.0) + v, 2)
    ext = [{"date": str(t)[:10], "kind": k, "amount": v} for t, k, v in fl if k in ("外部入金", "外部出金")]
    return {"since": str(marks[0]["run_hkt"]) if marks else None, "entries": out[-10:], "total_lines": tot,
            "external": ext,
            "total_equity_change": round(sum(x["equity_change"] for x in done), 2),
            "total_suspense": round(sum(x["suspense"] for x in done), 2), "marks": len(marks)}


def fund_external_html(ext, n):
    """[R262] 使用者 11-07「外部入金同出金都要紀錄」：逐筆列出（富途資金明細清算日），分開入金、出金合計。"""
    if not ext:
        return ""
    tin = sum(e["amount"] for e in ext if e["amount"] > 0)
    tout = sum(e["amount"] for e in ext if e["amount"] < 0)
    a = lambda v: f"{abs(v):,.0f}"                                    # 使用者 11-07：出金唔好顯示 + 號；金額唔帶正負號，用 emoji 分
    trs = "".join(f"<tr><td>{esc(e['date'])}</td><td>{'📥 入金' if e['amount'] > 0 else '📤 出金'}</td>"
                  f"<td style='text-align:right'>{a(e['amount'])}</td></tr>" for e in ext)
    net = tin + tout
    return (f"<p style='margin-top:10px'><b>💰 外部入金／出金紀錄（{esc(ext[0]['date'])} 起，港幣）</b></p>"
            "<div class='scroll'><table><tr><th>清算日</th><th>類別</th><th>金額</th></tr>" + trs
            + f"<tr><td><b>入金合計</b></td><td>📥</td><td style='text-align:right'><b>{a(tin)}</b></td></tr>"
              f"<tr><td><b>出金合計</b></td><td>📤</td><td style='text-align:right'><b>{a(tout)}</b></td></tr>"
              f"<tr><td><b>{'淨入金' if net >= 0 else '淨出金'}</b></td><td>{'📥' if net >= 0 else '📤'}</td>"
              f"<td style='text-align:right'><b>{a(net)}</b></td></tr></table></div>"
            "<p class='muted' style='font-size:12px'>來源：富途資金明細，證券戶口外部轉入／轉出；證券同期貨戶口之間嘅內部調撥唔計。</p>")


def fund_ledger_html(L, n):
    if not L or not L.get("marks"):
        return ""
    h = ("<div class='section'><b>📒 複式記帳（富途：證券＋期貨戶口，港幣）</b>"
         f"<p>期初分界 {esc(str(L.get('since') or '—'))} HKT；之後每日美期收市後、港股開市前記一次分界。</p>")
    if not L.get("entries"):
        return (h + "<p class='muted'>只有期初分界，下一個開市前分界記低之後就有第一張傳票。</p>"
                + fund_external_html(L.get("external"), n) + "</div>")

    def voucher(title, d_eq, lines, sus, flag=False, pending=False):
        rows = []
        dr = lambda v: (n(v), "") if v > 0 else ("", n(-v))
        a, b = dr(d_eq) if d_eq else ("", "")
        rows.append(f"<tr><td>富途權益（資產）</td><td style='text-align:right'>{a}</td><td style='text-align:right'>{b}</td></tr>")
        for k, v in lines.items():                                   # 收入／資本科目：正數記貸方，負數記借方
            c, d = ("", n(v)) if v > 0 else (n(-v), "")
            rows.append(f"<tr><td>{esc(k)}</td><td style='text-align:right'>{c}</td><td style='text-align:right'>{d}</td></tr>")
        if pending:
            mark = "⏳ 待補數據"
        else:
            mark = ("⚠️ " if flag else "✅ ") + n(sus)
        if sus and not pending:
            c, d = ("", n(sus)) if sus > 0 else (n(-sus), "")
            rows.append(f"<tr><td>暫記（未解釋）</td><td style='text-align:right'>{c}</td><td style='text-align:right'>{d}</td></tr>")
        s_ = 0.0 if pending else sus
        t_dr = max(d_eq, 0) + sum(max(-v, 0) for v in lines.values()) + max(-s_, 0)
        t_cr = max(-d_eq, 0) + sum(max(v, 0) for v in lines.values()) + max(s_, 0)
        return (f"<p style='margin-top:10px'><b>{esc(title)}</b>　暫記 {mark}</p><div class='scroll'><table>"
                "<tr><th>科目</th><th>借</th><th>貸</th></tr>" + "".join(rows)
                + f"<tr><td><b>合計</b></td><td style='text-align:right'><b>{n(t_dr)}</b></td>"
                  f"<td style='text-align:right'><b>{n(t_cr)}</b></td></tr></table></div>")

    done = [e for e in L["entries"] if not e["pending"]]
    bad = sum(1 for e in done if e["flag"])
    h += (f"<p>累計（{len(done)} 張傳票）：暫記合計 {n(L['total_suspense'])}，"
          f"{'✅ 借貸平衡' if not bad else f'⚠️ {bad} 張要核對'}</p>")
    h += voucher("累計（期初至今）", L["total_equity_change"], L["total_lines"], L["total_suspense"], bad > 0)
    for e in reversed(L["entries"]):
        h += voucher(f"{e['from']} → {e['to']} HKT", e["equity_change"], e["lines"], e["suspense"], e["flag"], e["pending"])
    h += ("<p class='muted' style='font-size:12px'>借＝富途權益增加（或收入／資本減少）；貸＝收入、出入金增加（或權益減少）。"
          "交易毛利按成交時間；手續費按富途每張單收費明細逐項記；到期期權用富途「现金交割」實數；未實現＝開倉至今，剔走已到期殘留同券商贈股；"
          "出入金、利息、費用來自富途資金明細（清算日）。期貨每日結算、權利金、股票交收屬交易現金，已經喺已實現／未實現入帳，唔重複記。"
          f"暫記超過 300 港幣或權益 0.05% 標 ⚠️（美元按 {FUTU_USD_HKD} 折算，富途按當時匯率，所以可能有幾十蚊匯率差）。"
          "「待補數據」＝分界之後嘅成交同資金明細未推上嚟，下次抓取之後自動計。</p>")
    return h + fund_external_html(L.get("external"), n) + "</div>"

def fund_performance(r, unreal, today=None):
    """[R207] 每月／每季／每年績效：已實現淨額（已扣手續費）、未實現（只計入現時所屬期間）、總盈虧、回報率、平倉筆數、勝率。
    回報率 ÷ 本金：FUND_REPORT_CAPITAL_HKD，冇設就用富途期貨戶口現時權益（近似；未計期間出入金）。"""
    today = today or datetime.now(HK_TZ).date()
    cur = {"month": today.strftime("%Y-%m"), "quarter": f"{today.year}Q{(today.month - 1) // 3 + 1}", "year": str(today.year)}
    u = (unreal or {}).get("total") or 0.0
    base = FUND_REPORT_CAPITAL_HKD or (unreal or {}).get("futu_equity") or 0.0
    out = {}
    for name, tab in (r.get("periods") or {}).items():
        keys = sorted(set(tab) | ({cur[name]} if unreal else set()))
        rows = []
        for k in keys:
            c = (tab.get(k) or {}).get("合計") or {}
            real = c.get("net", 0.0)
            un = u if (unreal and k == cur[name]) else 0.0
            tot = real + un
            rows.append({"period": k, "realized": round(real, 2), "unrealized": round(un, 2), "total": round(tot, 2),
                         "return_pct": round(tot / base * 100, 2) if base else None,
                         "closes": c.get("n", 0), "win_rate": round(c.get("win", 0) / c["n"] * 100, 1) if c.get("n") else None})
        out[name] = rows
    return {"capital_source": "FUND_REPORT_CAPITAL_HKD" if FUND_REPORT_CAPITAL_HKD else ("futu_equity" if base else None),
            "periods": out}


def fund_stats_notes(st, un=None):
    """[R214] 「要留意」：按詳細統計自動產生嘅提醒（唔含權益金額）。"""
    out = []
    if st.get("sharpe") is not None and (st.get("sharpe_days") or 0) < 120:
        out.append(f"Sharpe {st['sharpe']:.2f} 只用咗 {st['sharpe_days']} 個工作日數據，樣本太短、數字唔穩定；"
                   "要累積幾個月（至少約半年）先有參考價值。")
    if st.get("rrr") is not None and st["rrr"] < 1:
        out.append(f"RRR {st['rrr']:.2f} 細過 1：平均每筆蝕（{abs(st['avg_loss']):,.0f}）大過平均每筆賺（{st['avg_win']:,.0f}），"
                   f"主要靠勝率 {st['win_rate']:.0f}% 先有錢賺；勝率一跌就會轉蝕。"
                   f"打和勝率約 {1 / (1 + st['rrr']) * 100:.0f}%。")
    if st.get("largest_loss") is not None and st.get("avg_win") and abs(st["largest_loss"]) > 10 * st["avg_win"]:
        out.append(f"最大單筆虧損 {abs(st['largest_loss']):,.0f} 大過平均每筆賺嘅 10 倍"
                   f"（約 {abs(st['largest_loss']) / st['avg_win']:.0f} 筆賺錢交易先追得返），要留意止損紀律。")
    if st.get("total_pnl") and st.get("commissions") and st["commissions"] > 0.1 * abs(st["total_pnl"]):
        out.append(f"手續費 {st['commissions']:,.0f} 佔已實現淨盈虧約 {st['commissions'] / abs(st['total_pnl']) * 100:.0f}%，"
                   "交易頻率高嘅策略要計埋成本。")
    if st.get("avg_hold_loss_s") and st.get("avg_hold_win_s") and st["avg_hold_loss_s"] > st["avg_hold_win_s"]:
        out.append("蝕錢倉平均揸得耐過賺錢倉：可能有「蝕就死揸、賺就快走」嘅傾向。")
    if un and un.get("total") and st.get("total_pnl") and un["total"] < 0 and abs(un["total"]) > 0.15 * abs(st["total_pnl"]):
        out.append(f"未實現浮虧 {abs(un['total']):,.0f}（約已實現淨盈虧嘅 {abs(un['total']) / abs(st['total_pnl']) * 100:.0f}%），"
                   "平倉前總盈虧仲會變。")
    return out


def build_fund_report_page(r):
    head = (f"<div class='nav'><div class='brand'><h1 class='page-title'>📊 基金報告</h1></div>{page_nav('fund_report')}</div>"
            f"<p class='muted'>富途期貨戶口＋證券戶口全部產品嘅已實現盈虧，由 {esc(r['start'])} 起；先入先出計，美元按 {r['fx_usd_hkd']} 折港幣。"
            f"數據 {esc(r.get('fetched_hkt') or '—')} HKT（成交 {r['deals']} 筆，由 {esc(r.get('since') or '—')} 起攞，用嚟搵開倉成本）。</p>")
    n = lambda v: f"<span class='{'pos' if v >= 0 else 'neg'}'>{v:+,.0f}</span>"
    body = ""                                                         # [R386] 週報／月報移去最底（使用者 11-18）
    yr = r["periods"].get("year") or {}
    tot = sum(v.get("合計", {}).get("net", 0) for v in yr.values())
    un = r.get("unrealized")                                           # [R207] 未實現＋總盈虧
    ucard = (f"<div class='card'><div class='card-title'>未實現盈虧（現時持倉，{esc(str(un.get('asof') or '—'))} HKT）</div>"
             f"<div class='card-value'>{n(un['total'])}</div></div>"
             f"<div class='card'><div class='card-title'>總盈虧（已實現＋未實現）</div><div class='card-value'>{n(tot + un['total'])}</div></div>"
             if un else "<div class='card'><div class='card-title'>未實現盈虧</div><div class='card-value muted'>讀唔到持倉</div></div>")
    body += (f"<div class='grid'><div class='card'><div class='card-title'>已實現淨盈虧（港幣，{esc(r['start'])} 起）</div>"
             f"<div class='card-value'>{n(tot)}</div></div>{ucard}"
             f"<div class='card'><div class='card-title'>手續費</div><div class='card-value'>"
             f"{sum(v.get('合計', {}).get('fee', 0) for v in yr.values()):,.0f}</div></div></div>")
    perf = r.get("performance") or {}
    if perf.get("periods"):
        pct = lambda v: "<span class='muted'>—</span>" if v is None else f"<span class='{'pos' if v >= 0 else 'neg'}'>{v:+.2f}%</span>"
        wr = lambda v: "—" if v is None else f"{v:.0f}%"
        src = {"FUND_REPORT_CAPITAL_HKD": "設定本金", "futu_equity": "富途期貨＋證券戶口現時權益（近似）"}.get(perf.get("capital_source"), "未有本金")
        for name, zh in (("month", "每月"), ("quarter", "每季"), ("year", "每年")):
            rows = perf["periods"].get(name) or []
            if not rows:
                continue
            trs = "".join(f"<tr><td>{esc(x['period'])}</td><td>{n(x['realized'])}</td><td>{n(x['unrealized'])}</td><td>{n(x['total'])}</td>"
                          f"<td>{pct(x['return_pct'])}</td><td>{x['closes']}</td>"
                          f"<td>{wr(x['win_rate'])}</td></tr>" for x in reversed(rows))
            body += (f"<div class='section'><b>📈 {zh}績效（港幣）</b><div class='scroll'><table>"
                     "<tr><th>期間</th><th>已實現淨額</th><th>未實現</th><th>總盈虧</th><th>回報率</th><th>平倉筆數</th><th>勝率</th></tr>"
                     f"{trs}</table></div><p class='muted' style='font-size:12px'>回報率 ＝ 總盈虧 ÷ {src}；未實現只計入現時所屬期間；"
                     "勝率按每筆平倉成交（毛利 &gt; 0）。</p></div>")
    ba = r.get("by_account") or {}
    if ba.get("realized"):                                                 # [R214] 按戶口
        ur = ba.get("unrealized") or {}
        trs = "".join(f"<tr><td>{esc(k)}</td><td>{n(ba['realized'][k])}</td>"
                      + (f"<td>{n(ur.get(k, 0))}</td><td>{n(ba['realized'][k] + ur.get(k, 0))}</td>" if ur else "<td>—</td><td>—</td>")
                      + "</tr>" for k in ("期貨戶口", "證券戶口"))
        body += ("<div class='section'><b>按戶口（港幣）</b><div class='scroll'><table>"
                 f"<tr><th>戶口</th><th>已實現淨額</th><th>未實現</th><th>總盈虧</th></tr>{trs}</table></div>"
                 "<p class='muted' style='font-size:12px'>證券戶口＝美股、美股期權、港股；其餘（恒指／標普期貨同期權）屬期貨戶口。</p></div>")
    st = r.get("stats") or {}
    if st.get("trades"):                                                  # [R214] 詳細統計
        hm = lambda v: "—" if v is None else (f"{int(v // 3600)}h {int(v % 3600 // 60)}m" if v < 86400 * 3
                                              else f"{v / 86400:.1f} 日")
        m = lambda v: "<span class='muted'>—</span>" if v is None else n(v)
        x = lambda v, f="{:.2f}": "<span class='muted'>—</span>" if v is None else f.format(v)
        left = [("總盈虧（已實現淨額）", m(st["total_pnl"])), ("總手續費", x(st["commissions"], "{:,.0f}")),
                ("最大單筆盈利", m(st["largest_profit"])), ("最大單筆虧損", m(st["largest_loss"])),
                ("平均持倉時間（賺）", hm(st["avg_hold_win_s"])), ("平均持倉時間（蝕）", hm(st["avg_hold_loss_s"])),
                ("Profit factor（總賺 ÷ 總蝕）", x(st["profit_factor"])),
                ("RRR（平均賺 ÷ 平均蝕）", x(st["rrr"])),
                ("Sharpe ratio（年化）", x(st["sharpe"])),
                ("平倉筆數／勝率", f"{st['trades']}／{x(st['win_rate'], '{:.0f}%')}")]
        right = [("交易日數", str(st["trading_days"])), ("賺錢日", str(st["winning_days"])), ("蝕錢日", str(st["losing_days"])),
                 ("平均每日盈虧", m(st["avg_daily"])), ("平均賺錢日", m(st["avg_win_day"])), ("平均蝕錢日", m(st["avg_loss_day"])),
                 ("最佳一日", m(st["best_day"])), ("最差一日", m(st["worst_day"])),
                 ("平均每筆賺", m(st["avg_win"])), ("平均每筆蝕", m(st["avg_loss"]))]
        trs = "".join(f"<tr><td>{a}</td><td style='text-align:right'>{b}</td><td>{c}</td><td style='text-align:right'>{d}</td></tr>"
                      for (a, b), (c, d) in zip(left, right))
        body += ("<div class='section'><b>📋 詳細統計（Detailed Statistics，港幣，已實現）</b><div class='scroll'><table>"
                 f"{trs}</table></div><p class='muted' style='font-size:12px'>每筆＝先入先出每次平倉配對（毛利，未扣手續費）；"
                 "每日＝當日已實現淨額（已扣手續費）。Sharpe＝每個工作日淨盈虧（冇成交當 0）年化（×√252），無風險利率當 0；"
                 f"共 {st['sharpe_days']} 日。RRR＝平均每筆賺 ÷ 平均每筆蝕。</p></div>")
        notes = fund_stats_notes(st, r.get("unrealized"))                 # [R214] 要留意（按數據自動產生）
        if notes:
            body += ("<div class='section'><b>⚠️ 要留意：</b><ul style='margin:6px 0 0 18px; font-size:13px'>"
                     + "".join(f"<li>{esc(t)}</li>" for t in notes) + "</ul></div>")
    if un and un.get("by_product"):
        trs = "".join(f"<tr><td>{esc(k)}</td><td>{n(v)}</td></tr>" for k, v in un["by_product"].items())
        body += (f"<div class='section'><b>未實現盈虧（按產品，港幣，富途快照 {esc(str(un.get('asof') or '—'))} HKT）</b>"   # [R263] 加時間
                 "<div class='scroll'><table>"
                 f"<tr><th>產品</th><th>未實現</th></tr>{trs}<tr><td><b>合計</b></td><td>{n(un['total'])}</td></tr></table></div>"
                 "<div class='muted' style='font-size:12px'>開倉至今（對富途 App「持倉盈虧」）；富途期貨「未實現盈虧」只計上次結算後，兩者唔同。美元 × 7.8。</div></div>")
    body += fund_ledger_html(r.get("ledger"), n)                          # [R262] 複式記帳
    body += fund_fee_html(r.get("fee_table"), n)                          # [R262] 費用分類
    # [R259] 二次校對：使用者 11-07「二次校對不用」→ 網頁唔顯示（以 📒 複式記帳為準）；JSON 仍有 crosscheck 畀內部查
    for name, zh in (("month", "每月"), ("quarter", "每季"), ("year", "每年")):
        tab = r["periods"].get(name) or {}
        if not tab:
            continue
        keys = list(tab)
        cols = r["products"] + ["合計"]
        trs = "".join(f"<tr><td>{esc(p)}</td>" + "".join(
            f"<td>{n(tab[k][p]['net'])}</td>" if p in tab[k] else "<td class='muted'>—</td>" for k in keys) + "</tr>" for p in cols)
        fee = "<tr><td class='muted'>其中手續費</td>" + "".join(
            f"<td class='muted'>{tab[k].get('合計', {}).get('fee', 0):,.0f}</td>" for k in keys) + "</tr>"
        body += (f"<div class='section'><b>{zh}已實現淨盈虧（港幣，已扣手續費）</b><div class='scroll'><table>"
                 f"<tr><th>產品</th>{''.join(f'<th>{esc(k)}</th>' for k in keys)}</tr>{trs}{fee}</table></div></div>")
    if r["cash_flows"]:
        trs = "".join(f"<tr><td>{esc(c['month'])}</td><td>{esc(c['type'])}</td><td>{c['amount']:+,.2f}</td></tr>" for c in r["cash_flows"])
        body += ("<div class='section'><b>富途資金流水（對數用，原幣）</b><div class='scroll'><table>"
                 f"<tr><th>月份</th><th>類別</th><th>金額</th></tr>{trs}</table></div></div>")
    notes = "".join(f"<li>{esc(w)}</li>" for w in r["warnings"])
    body += ("<div class='section'><b>注意事項</b><ul style='margin:6px 0 0 18px; font-size:13px'>"
             "<li>已實現按先入先出計；未實現用富途每個持倉嘅浮動盈虧（pl_val，按富途成本價），兩者成本基礎可能略有差異。</li>"
             "<li>手續費按富途每張單嘅收費，計喺第一筆成交嗰日。</li>"
             f"<li>富途成交時間：期貨戶口當香港時間、證券戶口美股由美東時間轉香港時間；月份按香港時間分。</li>"
             f"{notes}</ul></div>")
    body += ops_reports_html(r.get("reports") or {})                     # [R386] 週報／月報放最底、加捲軸
    return html_page("基金報告", head + body + f"<p class='muted' style='font-size:12px'>JSON：<a href='?view=fund_report&amp;format=json'>"
                     "?view=fund_report&amp;format=json</a></p>")


def ops_reports_public():
    """[R174] 讀週報／月報公開版；讀唔到回空 dict（唔影響基金報告其他部分）。"""
    try:
        idx = gcs_read_json(OPS_REPORTS_PUBLIC_FILE, {})
    except StorageError as exc:
        log_event(f"⚠️ [週報／月報讀取失敗] {exc}", severity="WARNING", component="fund_report")
        return {}
    return idx if isinstance(idx, dict) else {}


def ops_reports_html(idx):
    """[R174] 最新週報、月報各一份展開，舊份摺疊。"""
    pre = ("<div style='max-height:420px; overflow-y:auto; border:1px solid rgba(128,128,128,.35); border-radius:6px; "   # [R386] 捲軸
           "padding:4px 10px; margin:8px 0 0'><pre style='white-space:pre-wrap; font-size:13px; line-height:1.65; margin:4px 0'>{}</pre></div>")
    blocks = ""
    for kind, zh in (("weekly", "🗓 週報"), ("monthly", "📘 月報")):
        rows = [r for r in idx.get(kind) or [] if isinstance(r, dict) and r.get("text")]
        if not rows:
            blocks += f"<div class='section'><b>{zh}</b><p class='muted'>未有（首份{'週日 09:00' if kind == 'weekly' else '每月 1 日 09:30'} HKT 產生）</p></div>"
            continue
        latest, older = rows[0], rows[1:]
        blocks += (f"<div class='section'><b>{zh}・{esc(str(latest.get('key')))}</b>"
                   f"<span class='muted' style='font-size:12px'>　產生 {esc(str(latest.get('generated_hkt') or '—'))} HKT</span>"
                   + pre.format(esc(str(latest["text"])))
                   + "".join(f"<details style='margin-top:6px'><summary class='muted'>{zh}・{esc(str(r.get('key')))}</summary>"
                             f"{pre.format(esc(str(r['text'])))}</details>" for r in older)
                   + "</div>")
    return (blocks + "<p class='muted' style='font-size:12px'>週報／月報公開版唔列權益絕對值；完整版只經 Telegram 發送。"
            "原料：逐日損益帳、IDEAS.md、評分卡、偏離監控、對帳表、流水線心跳、事件日曆。</p>")


def handle_fund_report_get(req):
    reports = ops_reports_public()
    try:
        doc = gcs_read_json(FUTU_PNL_FILE, {})
    except StorageError as exc:
        log_event(f"⚠️ [基金報告讀取失敗] {exc}", severity="ERROR", component="futu_pnl")
        doc = None
    if not doc or not doc.get("deals"):
        r = {"status": "empty", "message": "未有富途成交數據（使用者部機跑 gcp_ib/futu_pnl_export.py 推上嚟）",
             "reports": reports}
        if req.args.get("format") == "json":
            return _json_response(r)
        return html_page("基金報告", f"<div class='nav'><div class='brand'><h1 class='page-title'>📊 基金報告</h1></div>"
                                    f"{page_nav('fund_report')}</div><p class='muted'>{esc(r['message'])}</p>"
                                    + ops_reports_html(reports))
    r = futu_pnl_report(doc, req.args.get("start"))
    r["reports"] = reports
    try:                                                                  # [R207] 未實現＋績效
        risk_doc = gcs_read_json(FUTU_RISK_FILE, {})
    except StorageError as exc:
        log_event(f"⚠️ [基金報告：讀持倉失敗] {exc}", severity="WARNING", component="fund_report")
        risk_doc = None
    un = fund_unrealized(risk_doc)
    r["unrealized"] = {k: v for k, v in un.items() if k != "futu_equity"} if un else None   # 權益唔公開
    r["performance"] = fund_performance(r, un)
    yr = r["periods"].get("year") or {}                                    # [R214] 按戶口（期貨／證券）
    real = {}
    for v in yr.values():
        for prod, c in v.items():
            if prod != "合計":
                real[prod] = real.get(prod, 0.0) + c.get("net", 0.0)
    r["by_account"] = {"realized": fund_by_account(real), "unrealized": (un or {}).get("by_account")}
    try:                                                                  # [R259] 二次校對
        books = gcs_read_text("ops/books/pnl_daily.csv")
    except StorageError:
        books = None
    r["crosscheck"] = fund_crosscheck(risk_doc, r, books)
    try:                                                                  # [R262] 複式記帳
        marks = gcs_read_json(FUTU_LEDGER_MARKS_FILE, [])
    except StorageError:
        marks = []
    r["ledger"] = fund_ledger(marks, r)
    for k in ("ledger_events", "ledger_flows", "ledger_fetched_hkt"):
        r.pop(k, None)
    if req.args.get("format") == "json":
        return _json_response(r)
    return build_fund_report_page(r)


def futu_unmatched_text(run_hkt, rows):
    lines = [f"【總指揮｜發現未配對持倉】{run_hkt} HKT"]
    lines += [f"❓ {r['code']} {r['name']} 數量 {r['qty']:+g}" for r in rows]
    lines.append("請喺 POSITIONS.md 登記係邊個陣開，總指揮會加配對規則。只係通知，唔會落單。")
    return "\n".join(lines)


def futu_risk_alert_text(run_hkt, metrics, alerts, prev_alerts):
    """[R149] 警報有變（新出現、⚠→⛔ 升級、解除）先回傳通知文字；冇變回傳 ""。比較用「鍵＋級別」，百分比變唔算。"""
    level = lambda v: "⛔" if str(v).startswith(("⛔", "❌")) else "⚠"
    alerts = {k: v for k, v in alerts.items() if not k.startswith("margin")}            # 保證金另有 futu_margin_alert
    prev_alerts = {k: v for k, v in prev_alerts.items() if not k.startswith("margin")}
    new = [v for k, v in alerts.items() if k not in prev_alerts or level(prev_alerts[k]) != level(v)]
    cleared = [k for k in prev_alerts if k not in alerts]
    if not new and not cleared:
        return ""
    delta = next(iter((metrics.get("delta") or {}).values()), [None])[0]
    new = [f"〔{futu_alert_team(k)}〕{v}" for k, v in alerts.items() if v in new]
    lines = [f"【富途持倉風險（自動）】{run_hkt} HKT"] + new + [f"✅ 已解除〔{futu_alert_team(k)}〕：{k}" for k in cleared]
    lines.append(f"合計權益 {fmt_num(metrics.get('equity'), '{:,.0f}')}｜富途保證金緩衝 {fmt_num(metrics.get('cushion'), '{:,.0f}')}"
                 + (f"｜雲垂 Δ {delta:+.2f}" if isinstance(delta, (int, float)) else ""))
    return "\n".join(lines)                                                       # [R261] 使用者 10-24：刪「只係監控…」


# =============================================================================
# [R148] 界內證 vs 恒指期權掃描（futu/inline_push.py 推上嚟）。只存、只讀、唔影響下單。
# =============================================================================
INLINE_FILE = "futu/inline/latest.json"
INLINE_RUNS_DIR = "futu/inline/runs"
INLINE_HISTORY_DIR = "futu/inline/history"
INLINE_MAX_ROWS = 400
INLINE_ROW_FLOATS = ("lower", "upper", "bid", "ask", "forward", "days", "p_lo", "p_mid", "p_hi", "v_lo", "v_mid", "v_hi",
                     "sell_sub", "opt_fees", "lock_threshold", "condor_cost", "inline_cost", "premium_vs_mid", "lock_edge",
                     "sell_call", "buy_call", "buy_call2", "sell_call2", "inline_per_set")
INLINE_ROW_TEXTS = (("code", 16), ("name", 40), ("issuer", 20), ("expiry", 10), ("source", 80), ("error", 120))


def _inline_clean_row(raw):
    if not isinstance(raw, dict):
        return None
    row = {k: _futu_text(raw.get(k), n) for k, n in INLINE_ROW_TEXTS if raw.get(k) is not None}
    if not row.get("code"):
        return None
    for k in INLINE_ROW_FLOATS:
        if raw.get(k) is not None:
            row[k] = to_float(raw.get(k))
    if raw.get("inline_cheaper_than_condor") is not None:
        row["inline_cheaper_than_condor"] = bool(raw.get("inline_cheaper_than_condor"))
    return row


def handle_inline_scan(payload):
    """權杖已在 _dispatch_post 驗過。存最新一份、每次全文、按日摘要。沒內容 → 422；寫不進 GCS → 503。"""
    rows = [r for r in (_inline_clean_row(x) for x in (payload.get("rows") or [])[:INLINE_MAX_ROWS]) if r]
    if not rows:
        return jsonify({"status": "error", "message": "inline_scan: no rows"}), 422
    run_hkt = _futu_text(payload.get("run_hkt"), 16)
    ok_rows = [r for r in rows if r.get("lock_edge") is not None]
    prem = sorted(r["premium_vs_mid"] for r in ok_rows if r.get("premium_vs_mid") is not None)
    summary = {"run_hkt": run_hkt, "n": len(rows), "n_ok": len(ok_rows),
               "n_lock": sum(1 for r in ok_rows if r["lock_edge"] > 0),
               "n_cheaper_than_condor": sum(1 for r in ok_rows if r.get("inline_cheaper_than_condor")),
               "premium_median": prem[len(prem) // 2] if prem else None,
               "premium_min": prem[0] if prem else None, "premium_max": prem[-1] if prem else None,
               "forward": to_float(payload.get("forward")),
               "best": [{"code": r["code"], "lock_edge": r["lock_edge"], "lower": r.get("lower"), "upper": r.get("upper"),
                         "expiry": r.get("expiry")} for r in sorted(ok_rows, key=lambda r: -r["lock_edge"])[:3]]}
    doc = {"run_hkt": run_hkt, "received_utc": fmt_utc(), "received_ts": now_ts(),
           "script_version": _futu_text(payload.get("script_version"), 16), "owner": _futu_text(payload.get("owner"), 16),
           "source": _futu_text(payload.get("source"), 120), "summary": summary, "rows": rows}
    text = json.dumps(doc, ensure_ascii=False, default=str)
    try:
        gcs_write_text(INLINE_FILE, text)
    except StorageError as exc:
        log_event(f"⚠️ [界內證掃描寫入失敗] {exc}", severity="ERROR", component="inline_scan")
        return jsonify({"status": "error", "message": "storage write failed"}), 503
    warnings = []
    day = run_hkt[:10] if ARCHIVE_DATE_RE.match(run_hkt[:10]) else fmt_utc(fmt="%Y-%m-%d")
    hhmm = re.sub(r"\D", "", run_hkt[11:16]) or fmt_utc(fmt="%H%M")
    try:
        gcs_write_text(f"{INLINE_RUNS_DIR}/{day}/{hhmm}.json", text)
    except StorageError as exc:
        warnings.append("每次全文寫入失敗（最新一份已存）")
        log_event(f"⚠️ [界內證掃描全文寫入失敗] {exc}", severity="WARNING", component="inline_scan")

    def mutate(existing):
        kept = [r for r in (existing if isinstance(existing, list) else []) if isinstance(r, dict)
                and r.get("run_hkt") != summary["run_hkt"]]
        return kept + [summary], len(kept) + 1

    try:
        gcs_update(f"{INLINE_HISTORY_DIR}/{day}.json", mutate, default_factory=list)
    except StorageError as exc:
        warnings.append("按日摘要寫入失敗（最新一份已存）")
        log_event(f"⚠️ [界內證掃描摘要寫入失敗] {exc}", severity="WARNING", component="inline_scan")
    log_event(f"📐 [界內證掃描] {run_hkt} {summary['n']} 隻，鎖定 ✔ {summary['n_lock']}，比 condor 便宜 "
              f"{summary['n_cheaper_than_condor']}，溢價中位 {summary['premium_median']}", component="inline_scan")
    return jsonify({"status": "stored", "run_hkt": run_hkt, "n": summary["n"], "n_lock": summary["n_lock"],
                    "warnings": warnings}), 200


# =============================================================================
# [R150] 前向測試掃描（futu/scan_push.py 推上嚟）：kind 任意英數，列的欄位任意（數字／字串／布林），只存。
# =============================================================================
SCAN_DIR = "futu/scan"
SCAN_MAX_ROWS = 500
SCAN_MAX_KEYS = 40
SCAN_KIND_RE = re.compile(r"^[a-z0-9_]{1,24}$")


def _scan_clean_row(raw):
    if not isinstance(raw, dict):
        return None
    out = {}
    for k, v in list(raw.items())[:SCAN_MAX_KEYS]:
        k = _futu_text(k, 40)
        if not k:
            continue
        if isinstance(v, bool):
            out[k] = v
        elif isinstance(v, (int, float)):
            out[k] = v if math.isfinite(v) else None
        elif v is None:
            out[k] = None
        else:
            out[k] = _futu_text(v, 80)
    return out or None


LONGFEI_DIR = "longfei"                              # [R200] 🐉 龍飛陣（hsi_ai_trader）成績
LONGFEI_PRODUCTS = ["HSI", "SPY", "QQQ", "DIA", "TLT", "HYG", "GLD", "USO", "IWM", "EWJ", "FXI", "EWT", "INDA", "EZU", "EWU", "EWZ", "EWC",
                    "AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "TSLA"]   # [R202][R215][R225] 每隻產品一個程式，各存 longfei/<產品>/latest.json
# [R203] 使用者 10-16：美期冇報價權限，MES／MNQ／MYM 改美股 ETF SPY／QQQ／DIA
LONGFEI_PRODUCT_NAMES = {"HSI": "恒指大期", "MHI": "恒指小期", "MES": "微型標普", "MNQ": "微型納指", "MYM": "微型道指",
                         "SPY": "標普 500 ETF", "QQQ": "納指 100 ETF", "DIA": "道指 ETF",
                         "TLT": "美國 20 年以上國債", "HYG": "高收益企業債", "GLD": "黃金",
                         "USO": "原油", "IWM": "羅素 2000 中小型股",
                         "EWJ": "日本", "FXI": "中國大型股", "EWT": "台灣", "INDA": "印度", "EZU": "歐元區", "EWU": "英國", "EWZ": "巴西", "EWC": "加拿大",
                         "AAPL": "蘋果", "MSFT": "微軟", "NVDA": "輝達", "GOOGL": "Alphabet", "AMZN": "亞馬遜", "META": "Meta",
                         "TSLA": "特斯拉"}
LONGFEI_ETFS = set(LONGFEI_PRODUCTS) - {"HSI"}
LONGFEI_MAX_TRADES = 500
LONGFEI_MAX_DECISIONS = 30
LONGFEI_MAX_BYTES = 400_000
LONGFEI_ARCHIVE_MAX = 600                            # [R204] 每日每產品決策存檔上限（一日最多約 290 個）


def _longfei_base(product, trd_env):
    """[R209] 真倉（trd_env=REAL）存 longfei/real/<產品>/；模擬倉照舊 longfei/<產品>/（使用者 10-17：真倉同模擬倉並行、分開顯示）。"""
    return f"{LONGFEI_DIR}/real/{product}" if str(trd_env or "").upper() == "REAL" else f"{LONGFEI_DIR}/{product}"


def handle_longfei_push(payload):
    """[R200] 龍飛陣 VM 每 5 分鐘推上嚟嘅狀態、成交、最近決策（私人，只存 GCS longfei/latest.json）。"""
    status = payload.get("state")                    # 唔用 "status"：_payload_summary 會將佢寫入日誌
    trades = payload.get("trades")
    decisions = payload.get("decisions")
    if not isinstance(status, dict) or not isinstance(trades, list) or not isinstance(decisions, list):
        return jsonify({"status": "error", "message": "longfei_push: bad shape"}), 422
    doc = {"received_utc": fmt_utc(), "received_ts": now_ts(),
           "sent_utc": _futu_text(payload.get("sent_utc"), 32), "status": status,
           "trades": [t for t in trades if isinstance(t, dict)][-LONGFEI_MAX_TRADES:],
           "decisions": [d for d in decisions if isinstance(d, dict)][-LONGFEI_MAX_DECISIONS:]}
    text = json.dumps(doc, ensure_ascii=False, default=str)
    if len(text.encode("utf-8")) > LONGFEI_MAX_BYTES:
        return jsonify({"status": "error", "message": "longfei_push: too large"}), 413
    product = str(status.get("product") or "HSI").upper()
    if product not in LONGFEI_PRODUCT_NAMES:
        return jsonify({"status": "error", "message": "longfei_push: unknown product"}), 422
    base = _longfei_base(product, status.get("trd_env"))   # [R209] 真倉同模擬倉分開存
    try:
        gcs_write_text(f"{base}/latest.json", text)
    except StorageError as exc:
        log_event(f"⚠️ [龍飛陣寫入失敗] {exc}", severity="ERROR", component="longfei")
        return jsonify({"status": "error", "message": "storage write failed"}), 503
    # [R204] 覆盤用：決策按日（香港時間）累積存檔，按 ts 去重；latest.json 只得最近 30 個
    by_day = {}
    for d in doc["decisions"]:
        ts = str(d.get("ts") or "")
        if ARCHIVE_DATE_RE.match(ts[:10]):
            by_day.setdefault(ts[:10], []).append(d)
    for day, rows in by_day.items():
        def mutate(existing, rows=rows):
            kept = [r for r in (existing if isinstance(existing, list) else []) if isinstance(r, dict)]
            seen = {r.get("ts") for r in kept}
            new = [r for r in rows if r.get("ts") not in seen]
            return (kept + new)[-LONGFEI_ARCHIVE_MAX:], len(new)
        try:
            gcs_update(f"{base}/decisions/{day}.json", mutate, default_factory=list)
        except StorageError as exc:
            log_event(f"⚠️ [龍飛陣決策存檔失敗] {product} {day} {exc}", severity="WARNING", component="longfei")
    return jsonify({"status": "stored", "product": product, "real": base != f"{LONGFEI_DIR}/{product}",
                    "trades": len(doc["trades"]),
                    "decisions": len(doc["decisions"])}), 200


# =============================================================================
# [R357] 🐯 虎翼（大跌股賣期權：short put／short call；使用者 2026-10-30 開陣，會落實倉）
# 虎翼工作階段（分支 claude/huyi-bigdrop-options）用 action=huyi_push 推 JSON，存私人 GCS huyi/latest.json；
# 網頁 ?view=huyi 只顯示，唔重算、唔落單。實倉規則未定之前，候選只係紙上紀錄。
# =============================================================================
HUYI_FILE = "huyi/latest.json"
HUYI_MAX_ROWS = 200
HUYI_MAX_BYTES = 300_000
HUYI_ROW_KEYS = ("date", "market", "code", "name", "drop_pct", "close", "atm_iv", "rv63", "rho", "rho_star",
                 "leg", "strike", "expiry", "premium", "status", "note", "pnl_pct")


def _huyi_rows(rows):
    out = []
    for r in (rows if isinstance(rows, list) else [])[:HUYI_MAX_ROWS]:
        if isinstance(r, dict):
            out.append({k: (to_float(r[k]) if isinstance(r.get(k), (int, float)) else _futu_text(r.get(k), 80))
                        for k in HUYI_ROW_KEYS if r.get(k) is not None})
    return out


def handle_huyi_push(payload):
    """[R357] 虎翼推上嚟嘅候選、紙上紀錄、規則狀態（只存 GCS huyi/latest.json）。"""
    doc = {"received_utc": fmt_utc(), "asof_hkt": _futu_text(payload.get("asof_hkt"), 32),
           "mode": _futu_text(payload.get("mode") or "paper", 16),
           "rules": _futu_text(payload.get("rules"), 600),
           "candidates": _huyi_rows(payload.get("candidates")),
           "paper": _huyi_rows(payload.get("paper")),
           "notes": [_futu_text(x, 300) for x in (payload.get("notes") or [])[:20] if x]}
    text = json.dumps(doc, ensure_ascii=False)
    if len(text.encode("utf-8")) > HUYI_MAX_BYTES:
        return jsonify({"status": "error", "message": "huyi_push: too large"}), 413
    try:
        gcs_write_text(HUYI_FILE, text)
    except StorageError as exc:
        log_event(f"⚠️ [虎翼寫入失敗] {exc}", severity="ERROR", component="huyi")
        return jsonify({"status": "error", "message": "storage write failed"}), 503
    return jsonify({"status": "stored", "candidates": len(doc["candidates"]), "paper": len(doc["paper"])}), 200


HUYI_COLS = (("date", "日期"), ("market", "市場"), ("code", "代號"), ("name", "名稱"), ("drop_pct", "單日跌幅"),
             ("close", "收市"), ("atm_iv", "平值 IV"), ("rv63", "RV63"), ("rho", "ρ"), ("rho_star", "ρ*"),
             ("leg", "腳"), ("strike", "行使價"), ("expiry", "到期"), ("premium", "權利金"), ("status", "狀態"),
             ("pnl_pct", "損益 %"), ("note", "備註"))


def _huyi_table(rows):
    cols = [(k, zh) for k, zh in HUYI_COLS if any(k in r for r in rows)]
    def cell(k, v):
        if v is None:
            return "<td class='muted'>—</td>"
        if k in ("drop_pct", "pnl_pct") and isinstance(v, float):
            return f"<td><span class='{'pos' if v >= 0 else 'neg'}'>{v:+.1f}%</span></td>"
        if k in ("atm_iv", "rv63") and isinstance(v, float):
            return f"<td>{v * 100:.1f}%</td>" if v < 3 else f"<td>{v:.1f}%</td>"
        if isinstance(v, float):
            return f"<td>{v:,.2f}</td>"
        return f"<td>{esc(v)}</td>"
    head = "".join(f"<th>{zh}</th>" for _, zh in cols)
    body = "".join("<tr>" + "".join(cell(k, r.get(k)) for k, _ in cols) + "</tr>" for r in rows)
    return f"<div class='scroll'><table><tr>{head}</tr>{body}</table></div>"


def build_huyi_page(doc):
    mode = (doc or {}).get("mode") or "paper"
    badge = ("<span class='neg'>⚠ 實倉</span>" if mode == "live" else "📝 紙上（實倉規則未定，唔出落單指令）")
    body = (f"<div class='nav'><div class='brand'><h1 class='page-title'>🐯 虎翼</h1></div>{page_nav('huyi')}</div>"
            "<p class='muted'>大跌股賣期權：S&amp;P 500／恒指成分股單日跌 ≥ 8% 之後，按「平值 IV ÷ 大跌前 RV63」（ρ）"
            "揀賣 95% 現金擔保 put 或 105% call。2026-10-30 開陣。</p>"
            f"<div class='grid'><div class='card'><div class='card-title'>狀態</div><div class='card-value'>{badge}</div></div>"
            f"<div class='card'><div class='card-title'>數據時間</div><div class='card-value'>"
            f"{esc((doc or {}).get('asof_hkt') or '未有')}</div></div></div>")
    body += ("<div class='section'><b>研究判決（stock_research/BIGDROP_OPTIONS_PREREG.md）</b><div class='scroll'><table>"
             "<tr><th>腳</th><th>判決</th><th>損益平衡 ρ*</th><th>備註</th></tr>"
             "<tr><td>賣 95% 現金擔保 put</td><td>🔍 觀察</td><td>美 0.90／港 ≤ 0.80</td>"
             "<td>隨機日一樣有優勢，唔係大跌特有；美股數據覆蓋約 55%（下市股缺，對賣 put 有利嘅偏差）</td></tr>"
             "<tr><td>賣 105% call</td><td>❔ 不確定</td><td>—</td><td>只做紙上</td></tr></table></div>"
             "<p class='muted' style='font-size:12px'>ρ 高過 ρ* 先有優勢；ρ＝候選當日平值 IV ÷ 大跌前 63 日實際波動。</p></div>")
    rules = (doc or {}).get("rules")
    body += ("<div class='section'><b>實倉規則</b>"
             + (f"<p>{esc(rules)}</p>" if rules else
                "<p class='muted'>未定（使用者稍後定）：每筆上限、同時最多幾筆、美／港、行使價、到期、被行使接貨點處理。"
                "定之前只出候選同紙上紀錄。開實倉前先登記 POSITIONS.md 並通知總指揮。</p>") + "</div>")
    cands = (doc or {}).get("candidates") or []
    body += ("<div class='section'><b>今日候選</b>"
             + (_huyi_table(cands) if cands else "<p class='muted'>暫時冇候選（或者虎翼未推數據）。</p>") + "</div>")
    paper = (doc or {}).get("paper") or []
    body += ("<div class='section'><b>紙上紀錄</b>"
             + (_huyi_table(paper) if paper else "<p class='muted'>未有紀錄。</p>") + "</div>")
    notes = (doc or {}).get("notes") or []
    if notes:
        body += ("<div class='section'><b>注意</b><ul style='margin:6px 0 0 18px; font-size:13px'>"
                 + "".join(f"<li>{esc(n)}</li>" for n in notes) + "</ul></div>")
    body += ("<p class='muted' style='font-size:12px'>只係資訊、唔係落單指令；報價只作參考，落單以券商即時價為準。"
             "JSON：<a href='?view=huyi&amp;format=json'>?view=huyi&amp;format=json</a></p>")
    return html_page("虎翼", body)


def handle_huyi_get(req):
    try:
        doc = gcs_read_json(HUYI_FILE, {})
    except StorageError as exc:
        log_event(f"⚠️ [虎翼頁讀取失敗] {exc}", severity="WARNING", component="huyi")
        doc = {}
    doc = doc if isinstance(doc, dict) else {}
    if req.args.get("format") == "json":
        return _json_response({"status": "ok" if doc else "empty", **{k: v for k, v in doc.items() if k != "received_utc"}})
    return build_huyi_page(doc)


LONGFEI_BARS_MAX_ROWS = 1500                         # [R218] 一日 1 分鐘 K 線：美股連盤前盤後 960 條、恒指日夜盤約 1,000 條


def _lf_bar_row(r):
    """[R218] ["HH:MM", o, h, l, c, v]；格式唔啱就丟。"""
    if not (isinstance(r, list) and len(r) == 6 and isinstance(r[0], str) and re.fullmatch(r"\d{2}:\d{2}", r[0])):
        return None
    try:
        nums = [float(x) for x in r[1:]]
    except (TypeError, ValueError):
        return None
    return [r[0]] + nums if all(math.isfinite(x) for x in nums) else None


def handle_longfei_bars(payload):
    """[R218] 龍飛陣 VM 收市後推上嚟嘅 1 分鐘 OHLC（私人，只存 GCS longfei/bars/<產品>/<日>.json；同日再推會覆蓋）。
    模擬倉同真倉睇同一個市場，所以唔分 real。網頁唔顯示，留俾覆盤同回測。"""
    product = str(payload.get("product") or "").upper()
    day = str(payload.get("date") or "")
    bars = payload.get("bars")
    if product not in LONGFEI_PRODUCT_NAMES or not ARCHIVE_DATE_RE.match(day) or not isinstance(bars, list):
        return jsonify({"status": "error", "message": "longfei_bars: bad shape"}), 422
    if len(bars) > LONGFEI_BARS_MAX_ROWS:
        return jsonify({"status": "error", "message": "longfei_bars: too many rows"}), 413
    rows = [x for x in (_lf_bar_row(r) for r in bars) if x]
    doc = {"product": product, "date": day, "received_utc": fmt_utc(),
           "fields": ["t", "o", "h", "l", "c", "v"], "bars": rows}
    try:
        gcs_write_text(f"{LONGFEI_DIR}/bars/{product}/{day}.json",
                       json.dumps(doc, ensure_ascii=False, separators=(",", ":")))
    except StorageError as exc:
        log_event(f"⚠️ [龍飛陣 K 線存檔失敗] {product} {day} {exc}", severity="WARNING", component="longfei")
        return jsonify({"status": "error", "message": "storage write failed"}), 503
    return jsonify({"status": "stored", "product": product, "date": day, "rows": len(rows),
                    "dropped": len(bars) - len(rows)}), 200


def handle_scan_push(payload):
    kind = _futu_text(payload.get("kind"), 24).lower()
    if not SCAN_KIND_RE.match(kind):
        return jsonify({"status": "error", "message": "scan_push: bad kind"}), 422
    rows = [r for r in (_scan_clean_row(x) for x in (payload.get("rows") or [])[:SCAN_MAX_ROWS]) if r]
    summary = _scan_clean_row(payload.get("summary")) or {}
    if not rows and not summary:
        return jsonify({"status": "error", "message": "scan_push: no rows/summary"}), 422
    run_hkt = _futu_text(payload.get("run_hkt"), 16)
    summary = {"run_hkt": run_hkt, "n": len(rows), **summary}
    doc = {"kind": kind, "run_hkt": run_hkt, "received_utc": fmt_utc(), "received_ts": now_ts(),
           "script_version": _futu_text(payload.get("script_version"), 16), "owner": _futu_text(payload.get("owner"), 16),
           "note": _futu_text(payload.get("note"), 200), "summary": summary, "rows": rows}
    text = json.dumps(doc, ensure_ascii=False, default=str)
    try:
        gcs_write_text(f"{SCAN_DIR}/{kind}/latest.json", text)
    except StorageError as exc:
        log_event(f"⚠️ [掃描寫入失敗] {kind} {exc}", severity="ERROR", component="scan_push")
        return jsonify({"status": "error", "message": "storage write failed"}), 503
    warnings = []
    day = run_hkt[:10] if ARCHIVE_DATE_RE.match(run_hkt[:10]) else fmt_utc(fmt="%Y-%m-%d")
    hhmm = re.sub(r"\D", "", run_hkt[11:16]) or fmt_utc(fmt="%H%M")
    try:
        gcs_write_text(f"{SCAN_DIR}/{kind}/runs/{day}/{hhmm}.json", text)
    except StorageError as exc:
        warnings.append("每次全文寫入失敗（最新一份已存）")
        log_event(f"⚠️ [掃描全文寫入失敗] {kind} {exc}", severity="WARNING", component="scan_push")

    def mutate(existing):
        kept = [r for r in (existing if isinstance(existing, list) else []) if isinstance(r, dict)
                and r.get("run_hkt") != summary["run_hkt"]]
        return kept + [summary], len(kept) + 1

    try:
        gcs_update(f"{SCAN_DIR}/{kind}/history/{day}.json", mutate, default_factory=list)
    except StorageError as exc:
        warnings.append("按日摘要寫入失敗（最新一份已存）")
        log_event(f"⚠️ [掃描摘要寫入失敗] {kind} {exc}", severity="WARNING", component="scan_push")
    log_event(f"🔎 [前向掃描] {kind} {run_hkt} {len(rows)} 列 {json.dumps(summary, ensure_ascii=False)[:200]}", component="scan_push")
    return jsonify({"status": "stored", "kind": kind, "run_hkt": run_hkt, "n": len(rows), "warnings": warnings}), 200


def handle_scan_api_get(req):
    """?view=scan&kind=cbbc&format=json → 最新；&date=YYYY-MM-DD → 該日逐次摘要。"""
    kind = _futu_text(req.args.get("kind"), 24).lower()
    if not SCAN_KIND_RE.match(kind):
        return _json_response({"status": "error", "message": "kind 須為英數底線"}, 400)
    day = _futu_text(req.args.get("date"), 10)
    try:
        if day:
            if not ARCHIVE_DATE_RE.match(day):
                return _json_response({"status": "error", "message": "date 格式須為 YYYY-MM-DD"}, 400)
            data = gcs_read_json(f"{SCAN_DIR}/{kind}/history/{day}.json", [])
            return _json_response({"status": "ok" if data else "empty", "kind": kind, "date": day, "runs": data}, 200)
        doc = gcs_read_json(f"{SCAN_DIR}/{kind}/latest.json", None)
    except StorageError:
        return _json_response({"status": "error", "message": "storage read failed"}, 503)
    if not doc:
        return _json_response({"status": "empty", "kind": kind, "message": "尚未收到此類掃描"}, 200)
    age = None if doc.get("received_ts") is None else int(now_ts() - doc["received_ts"])
    return _json_response({"status": "ok", "age_sec": age, **doc}, 200)


def handle_inline_api_get(req):
    """?view=inline&format=json → 最新一次掃描；&date=YYYY-MM-DD → 該日逐次摘要。"""
    day = _futu_text(req.args.get("date"), 10)
    try:
        if day:
            if not ARCHIVE_DATE_RE.match(day):
                return _json_response({"status": "error", "message": "date 格式須為 YYYY-MM-DD"}, 400)
            data = gcs_read_json(f"{INLINE_HISTORY_DIR}/{day}.json", [])
            return _json_response({"status": "ok" if data else "empty", "date": day, "runs": data}, 200)
        doc = gcs_read_json(INLINE_FILE, None)
    except StorageError:
        return _json_response({"status": "error", "message": "storage read failed"}, 503)
    if not doc:
        return _json_response({"status": "empty", "message": "尚未收到界內證掃描"}, 200)
    age = None if doc.get("received_ts") is None else int(now_ts() - doc["received_ts"])
    return _json_response({"status": "ok", "age_sec": age, **doc}, 200)


def futu_symbol_file(symbol):
    return f"{FUTU_SYMBOL_DIR}/{ARCHIVE_SAFE_RE.sub('_', symbol)}.json"


def futu_archive(snapshot):
    """K 線按 time_key 的日期（美東）分檔；期權每次推送記一列，日期跟最新 K 線同一天。
    回傳警告清單（封存失敗不影響 stored）。"""
    symbol = snapshot["symbol"]
    kline = (snapshot.get("kline_type") or "K_5M").lower()
    by_day = {}
    for bar in snapshot.get("bars") or []:
        by_day.setdefault(bar["time_key"][:10], []).append(bar)
    bars = snapshot.get("bars") or []
    option_day = bars[-1]["time_key"][:10] if bars else snapshot["received_utc"][:10]
    spot = bars[-1].get("close") if bars else None
    asof_ts = round(float(snapshot["received_ts"]), 3)
    option_rows = [{"asof_utc": snapshot["received_utc"], "asof_ts": asof_ts, "spot": spot, **row}
                   for row in snapshot.get("options") or []]
    try:
        for day, rows in by_day.items():
            archive_merge(f"futu_{kline}", symbol, day, rows, ("time_key",))
        archive_merge("futu_options", symbol, option_day, option_rows, ("asof_ts", "code"))
        return []
    except StorageError as exc:
        log_event(f"⚠️ [Futu 封存失敗] {exc}", severity="WARNING", component="futu")
        return ["按日封存寫入失敗（最新快照已存，下一次推送會補 K 線）"]


def read_futu_snapshot(symbol=None):
    try:
        data = gcs_read_json(futu_symbol_file(symbol) if symbol else FUTU_SNAPSHOT_FILE, {})
        return data if isinstance(data, dict) else {}
    except StorageError as exc:
        print(f"⚠️ [Futu 行情讀取失敗] {exc}", flush=True)
        return {"error": str(exc)}


def futu_age_sec(snap, now=None):
    received = to_float(snap.get("received_ts"))
    return None if received is None else max(0.0, (now or now_ts()) - received)


# =============================================================================
# 📏 即月期貨日線序列與波幅頁  [R97]
# =============================================================================
FUTU_DAILY_DIR = "futu/daily"
FUTU_SERIES_SUFFIX = "_FRONT"                    # 本地腳本 v6 的即月期貨別名
FUTU_DAILY_KEEP = 800                            # 約三年交易日
FUTU_RANGE_DEFAULT = "HK.HSI_FRONT"
HK_TZ = ZoneInfo("Asia/Hong_Kong")
NY_TZ = ZoneInfo("America/New_York")
# [R127] 市場設定：代號前綴 → 時區、交易日切法、文字。shift = 把當地時間加多少小時後取日期就是交易日
#   HK：09:00 起算同一天（日市＋當晚夜市）→ shift −9；US：CME 全段 18:00（前一天）至 17:00，日期取收市那天 → shift +6。
MARKETS = {
    "HK": {"key": "HK", "tz": HK_TZ, "shift": -9, "calendar": True, "preopen": ("03:05", "09:15"), "end": (1, "03:00"),
           "start_hour": 9, "c_cut_day": "16:30", "snake_split": True,                 # [R130] 交易日起點、C 時間點、蛇日分日市／夜市
           "reviews": {"noon": ("🕛", "午市收市檢討", "12:00"), "close": ("🕟", "日市收市檢討", "16:30"),      # [R133] 三次檢討
                       "night": ("🌙", "全日收市檢討（日市＋夜市）", None)},
           "review_label": {"noon": "上午", "close": "日市", "night": "全日"}, "night_split": ("16:30", "日市", "夜市"),
           "reviews_zh": "12:00／16:30／03:00",
           "zh": "恒指即月期貨", "title": "🌬️ 風揚陣・恒指即月期貨波幅", "view": "futu_range", "icon": "🌬️",
           "session_zh": "日市＋當晚夜市", "hours_zh": "交易日 = 日市 09:15–16:30 ＋ 當晚夜市至翌日 03:00",
           "day_zh": "香港時間 09:00 至翌日 09:00：日市 09:15–16:30 加當晚夜市 17:15–翌日 03:00（跟富途日 K 不同）",
           "open_zh": "09:15 開市後", "unit_zh": "恒指期貨每點 HK$50，小型恒指 HK$10", "intraday": True,
           "iv_alias": "HK.HSI_IV", "iv_src_zh": "恒指期權"},                                  # [R178] futu/iv_push.py
    "US": {"key": "US", "tz": NY_TZ, "shift": 6, "calendar": False, "preopen": ("18:00", "19:00"), "end": (0, "17:00"),
           "start_hour": 18, "c_cut_day": "16:00", "snake_split": False,               # [R130] 整段 23 小時當一天；C 看 16:00 RTH 收市
           "har_point": "median", "har_extra": True,                                   # [R231] 中位做中間值＋前一日升跌、星期一／五
           "period_ratio": {"week": (0.678, 1.053, 1.771), "month": (0.754, 1.123, 2.117)},  # [R231] ES 2016+ yfinance 校準（10%／50%／90%）
           "reviews": {"noon": ("🕤", "隔夜時段檢討（前一天 18:00 至 09:30 ET）", "09:30"), "close": ("🕓", "RTH 收市檢討（至 16:00 ET）", "16:00"),
                       "night": ("🌙", "全日收市檢討（CME 全段）", None)},                              # [R133]
           "review_label": {"noon": "隔夜時段", "close": "開市至 RTH 收市", "night": "全日"}, "night_split": ("09:30", "隔夜", "日間（RTH＋尾段）"),
           "reviews_zh": "09:30／16:00／17:00 ET",
           "zh": "ES 標普 500 期貨", "title": "🇺🇸 風揚陣・ES 標普 500 期貨波幅", "view": "es_range", "icon": "🇺🇸",
           "session_zh": "CME 全段 23 小時", "hours_zh": "交易日 = CME 全段：紐約時間前一天 18:00 至當天 17:00（香港 06:00／07:00 至翌日 05:00／06:00）",
           "day_zh": "紐約時間前一天 18:00 至當天 17:00（CME 全段 23 小時），日期取收市那天；數據是 yfinance 的連續合約日線，轉月不做價差調整",
           "open_zh": "有 5 分 K 推送後", "unit_zh": "ES 每點 US$50，小型 MES US$5", "intraday": False,
           "short": "ES", "pt_zh": "US$50", "opt_zh": "ES 週期權（週五到期，每點 US$50）", "step": 25,
           "iv_alias": "US.ES_IV", "iv_src_zh": "SPX 指數期權（同 ES 一樣係標普 500）", "iv_ref": "VIX（CBOE 30 日 IV）", "cap_zh": "US$30,000",
           "events_zh": "聯儲議息、非農、CPI", "empty_hint": "本地執行 futu/mt5_push.py --backfill 400 補歷史（MT5_SYMBOLS 含 SP500ft:US.ES_FRONT），之後每 5 分鐘自動更新。"},
}
# [R158] 🇺🇸 NQ 納指 100 期貨：與 ES 共用整套美股設定（key 仍是 US → 時區、交易日、高低位分布、檢討都一樣），只換名稱、單位、期權文字。
MARKETS["NQ"] = {**MARKETS["US"],
                 "zh": "NQ 納指 100 期貨", "title": "🇺🇸 風揚陣・NQ 納指 100 期貨波幅", "view": "nq_range",
                 "unit_zh": "NQ 每點 US$20，微型 MNQ US$2", "short": "NQ", "pt_zh": "US$20",
                 "period_ratio": {"week": (0.715, 1.052, 1.810), "month": (0.739, 1.139, 1.849)},  # [R231] NQ 2016+ yfinance 校準
                 "opt_zh": "NQ 週期權（週五到期，每點 US$20）", "step": 100,
                 "iv_alias": "US.NQ_IV", "iv_src_zh": "NDX 指數期權（同 NQ 一樣係納指 100）", "iv_ref": "VXN（CBOE 納指 100 30 日 IV）", "cap_zh": "US$30,000",
                 "day_zh": "紐約時間前一天 18:00 至當天 17:00（CME 全段 23 小時），日期取收市那天；日線係 yfinance 的 NQ=F 連續合約（R230），轉月不做價差調整",
                 "empty_hint": "本地執行 futu/mt5_push.py --backfill 400 補歷史（MT5_SYMBOLS 含 NAS100ft:US.NQ_FRONT），之後每 5 分鐘自動更新。"}
ES_SYMBOL = "US.ES_FRONT"
NQ_SYMBOL = "US.NQ_FRONT"                                   # [R158]


# [R159] 風揚陣各波幅頁配色（今日／本週／本月卡頂邊、進度條、標題）：恒指用預設藍綠紫，ES、NQ 各用另一組，一眼分得出。
FY_THEMES = {"es_range": ("#d9480f", "#f08c00", "#a61e4d"),   # ES：橙／琥珀／洋紅
             "nq_range": ("#0b7285", "#1098ad", "#364fc7")}   # NQ：青／淺青／靛（按頁面 view；NQ 市場 key 仍是 US）


def fy_theme_css(key):
    t = FY_THEMES.get(key)
    if not t:
        return ""
    d, w, mo = t
    return (f"<style>.fy-card{{border-top-color:{d}}} .fy-card.week{{border-top-color:{w}}} .fy-card.month{{border-top-color:{mo}}} "
            f".fy-bar > div{{background:{d}}} .fy-steps b{{color:{d}}} .fy-howto{{border-left-color:{d}}} "
            f".fy-hero{{border-left:6px solid {d}}} .page-title{{color:{d}}}</style>")


def futu_market(symbol=None):
    sym = str(symbol or "").upper()
    if sym.startswith("US.NQ") or sym.startswith("US.MNQ"):       # [R158] 納指 100 期貨：美股設定、NQ 文字
        return MARKETS["NQ"]
    return MARKETS["US" if sym.startswith("US.") else "HK"]


def futu_session_today(now=None, symbol=None):
    """現在屬於哪個交易日（HK：香港時間 09:00 前算前一天；US：紐約時間 18:00 起算下一天）。"""
    m = futu_market(symbol)
    t = (now or datetime.now(timezone.utc)).astimezone(m["tz"])
    return (t + timedelta(hours=m["shift"])).strftime("%Y-%m-%d")


def futu_session_end_passed(day, now, symbol=None):
    """[R127] 交易日 day 的收市時間過了沒有（HK：翌日 03:00 香港時間；US：當天 17:00 紐約時間）。"""
    m = futu_market(symbol)
    t = (now or datetime.now(timezone.utc)).astimezone(m["tz"])
    end = (datetime.strptime(day, "%Y-%m-%d") + timedelta(days=m["end"][0])).strftime("%Y-%m-%d") + " " + m["end"][1]
    return t.strftime("%Y-%m-%d %H:%M") >= end


def futu_daily_file(symbol):
    return f"{FUTU_DAILY_DIR}/{ARCHIVE_SAFE_RE.sub('_', symbol)}.json"


def futu_daily_merge(symbol, bars, source):
    """日 K 依日期合併進 futu/daily/<代號>.json（後到的蓋掉同一天）。回傳警告清單。"""
    rows = [{**bar, "time_key": bar["time_key"][:10], "source": source}
            for bar in bars if ARCHIVE_DATE_RE.match(bar["time_key"][:10])]
    if not rows:
        return []

    def mutate(existing):
        merged = {row.get("time_key"): row for row in (existing if isinstance(existing, list) else [])
                  if isinstance(row, dict)}
        before = dict(merged)
        merged.update({row["time_key"]: row for row in rows})
        if merged == before:
            return None, len(merged)
        ordered = [merged[key] for key in sorted(merged)][-FUTU_DAILY_KEEP:]
        return ordered, len(ordered)

    try:
        gcs_update(futu_daily_file(symbol), mutate, default_factory=list)
        return []
    except StorageError as exc:
        log_event(f"⚠️ [Futu 日線序列寫入失敗] {exc}", severity="WARNING", component="futu")
        return ["日線序列寫入失敗（按日封存已存，下一次推送會補）"]


def futu_range_rows(bars):
    """交易日 K → 每天一列（含昨收算出的波幅%、真實波幅、漲跌）。"""
    rows, prev_close = [], None
    for bar in bars:
        o, h, l, c = (to_float(bar.get(k)) for k in ("open", "high", "low", "close"))
        day = str(bar.get("time_key", ""))[:10]
        if None in (o, h, l, c) or not ARCHIVE_DATE_RE.match(day):
            continue
        rng = h - l
        tr = max(h, prev_close) - min(l, prev_close) if prev_close else rng
        rows.append({"date": day, "open": o, "high": h, "low": l, "close": c,
                     "volume": to_float(bar.get("volume")), "source": bar.get("source") or "",
                     "range": round(rng, 2), "true_range": round(tr, 2),
                     "range_pct": round(rng / prev_close * 100, 3) if prev_close else None,
                     "prev_close": prev_close,
                     "change": round(c - prev_close, 2) if prev_close else None})
        prev_close = c
    return rows


# ---- HAR 波幅預測  [R98] ------------------------------------------------------
# 回測（research/hsi_futures_range/）：恒指指數 2012 起 3,628 天，HAR（對數）對 20 日平均顯著較好
# （Diebold-Mariano p<0.001），80% 區間命中 81%；期貨 194 天各策略分不出高下。
# ln r_t = b0 + b1·ln r_{t−1} + b5·ln 平均(r_{t−5..t−1}) + b22·ln 平均(r_{t−22..t−1})，r = 波幅 ÷ 昨收。
# 每天只用之前的數據重新擬合（擴展視窗），預測 = exp(擬合值) × 殘差平滑係數，80% 區間 = 殘差 10%／90% 分位。
HAR_MIN_DAYS = 60
HAR_RESID_WINDOW = 500
FENGYANG_TAG = "【風揚陣】"                      # [R102] 八陣登記名，Telegram 訊息開頭


def _solve_linear(a, y):
    """小型線性方程組（高斯消去，部分選主元）。奇異 → None。"""
    n = len(y)
    m = [list(a[i]) + [y[i]] for i in range(n)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda i: abs(m[i][col]))
        if abs(m[pivot][col]) < 1e-12:
            return None
        m[col], m[pivot] = m[pivot], m[col]
        for i in range(col + 1, n):
            f = m[i][col] / m[col][col]
            for j in range(col, n + 1):
                m[i][j] -= f * m[col][j]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (m[i][n] - sum(m[i][j] * x[j] for j in range(i + 1, n))) / m[i][i]
    return x


def _quantile(sorted_values, q):
    pos = (len(sorted_values) - 1) * q
    lo = int(math.floor(pos))
    hi = min(lo + 1, len(sorted_values) - 1)
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (pos - lo)


def _har_cfg(symbol):
    """[R231] 各市場 HAR 設定：point＝中間預測用平均（mean，對數殘差 smearing）定中位（median）；
    extra＝加前一日跌幅／升幅（百分點）同星期一／星期五兩個虛擬變數。恒指維持原狀（R98）；ES／NQ 用 R231（research/us_futures/har_tune/）。"""
    if not symbol:
        return {"point": "mean", "extra": False}
    m = futu_market(symbol)
    return {"point": m.get("har_point", "mean"), "extra": bool(m.get("har_extra"))}


def _next_weekday(date_str):
    d = datetime.strptime(date_str, "%Y-%m-%d") + timedelta(days=1)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def har_forecasts(rows, last_n=None, symbol=None):
    """rows：已完結的交易日（依日期）。逐日前推：位置 t 的預測只用 t 之前的列。
    回傳 {位置 t: (預測點數, 80% 下限, 80% 上限)}；t = len(rows) 是下一個交易日。
    last_n：只算最後 last_n 個位置（擬合仍用全部歷史）。symbol：[R231] 按市場揀中間值同額外特徵（見 _har_cfg）。"""
    cfg = _har_cfg(symbol)
    keep = [i for i, row in enumerate(rows) if row.get("range_pct") and row["range_pct"] > 0]
    n = len(keep)
    if n < HAR_MIN_DAYS:
        return {}
    r = [rows[i]["range_pct"] / 100 for i in keep]
    lr = [math.log(x) for x in r]

    def feat(t):
        f = [1.0, lr[t - 1], math.log(sum(r[t - 5:t]) / 5), math.log(sum(r[t - 22:t]) / 22)]
        if cfg["extra"]:                                              # [R231] 前一日升跌、星期一／五
            prev = rows[keep[t - 1]]
            ret = (prev["close"] / prev["prev_close"] - 1) * 100 if prev.get("prev_close") else 0.0
            day = (datetime.strptime(rows[keep[t]]["date"], "%Y-%m-%d") if t < n
                   else _next_weekday(rows[keep[n - 1]]["date"]))
            f += [max(0.0, -ret), max(0.0, ret), 1.0 if day.weekday() == 0 else 0.0, 1.0 if day.weekday() == 4 else 0.0]
        return f

    k = len(feat(22))
    xtx = [[0.0] * k for _ in range(k)]
    xty = [0.0] * k
    feats, out = {}, {}
    first = max(HAR_MIN_DAYS, n + 1 - last_n) if last_n else HAR_MIN_DAYS
    for t in range(22, n + 1):
        if t >= first:
            beta = _solve_linear(xtx, xty)
            if beta is not None:
                start = max(22, t - HAR_RESID_WINDOW)
                res = sorted(lr[s] - sum(a * b for a, b in zip(feats[s], beta)) for s in range(start, t))
                smear = sum(math.exp(e) for e in res) / len(res) if cfg["point"] == "mean" else 1.0
                fitted = sum(a * b for a, b in zip(feat(t), beta))
                ref = rows[keep[t]]["prev_close"] if t < n else rows[-1]["close"]     # 昨收
                out[keep[t] if t < n else len(rows)] = (round(math.exp(fitted) * smear * ref, 1),
                                   round(math.exp(fitted + _quantile(res, 0.10)) * ref, 1),
                                   round(math.exp(fitted + _quantile(res, 0.90)) * ref, 1))
        if t < n:
            x = feats[t] = feat(t)
            for i in range(k):
                xty[i] += x[i] * lr[t]
                for j in range(k):
                    xtx[i][j] += x[i] * x[j]
    return out


def futu_range_stats(bars, today, symbol=None):
    """交易日 K（已排序）→ 每天的波幅與過去一年的統計。today：目前的交易日 YYYY-MM-DD。
    波幅 = 高 − 低；真實波幅 TR = max(高, 昨收) − min(低, 昨收)；波幅% = 波幅 ÷ 昨收。
    日期 ≥ today 的最後一根還在交易（日市或當晚夜市未完），不進平均。"""
    since = (datetime.strptime(today, "%Y-%m-%d") - timedelta(days=365)).strftime("%Y-%m-%d")
    all_rows = futu_range_rows(bars)
    all_partial = bool(all_rows) and all_rows[-1]["date"] >= today
    completed = all_rows[:-1] if all_partial else all_rows
    shown = sum(1 for row in completed if row["date"] >= since)
    har = har_forecasts(completed, symbol=symbol)                 # [R98] 逐日前推的 HAR 預測（[R104] 全部歷史，給命中率用；[R231] 按市場）
    for i, row in enumerate(completed):
        if i in har:
            row["forecast"], row["forecast_lo"], row["forecast_hi"] = har[i]
    nxt = har.get(len(completed))
    if all_partial and nxt:
        all_rows[-1]["forecast"], all_rows[-1]["forecast_lo"], all_rows[-1]["forecast_hi"] = nxt
    rows = [row for row in all_rows if row["date"] >= since]
    partial = all_partial
    done = rows[:-1] if partial else rows
    ranges = sorted(row["range"] for row in done)

    def avg(values):
        return round(sum(values) / len(values), 2) if values else None

    last = done[-1] if done else None
    summary = {
        "days": len(done),
        "first_date": done[0]["date"] if done else None,
        "last_date": last["date"] if last else None,
        "avg_range": avg(ranges),
        "median_range": (ranges[len(ranges) // 2] if len(ranges) % 2 else
                         round((ranges[len(ranges) // 2 - 1] + ranges[len(ranges) // 2]) / 2, 2)) if ranges else None,
        "avg_range_20": avg([row["range"] for row in done[-20:]]),
        "atr_14": avg([row["true_range"] for row in done[-14:]]),
        "avg_range_pct": avg([row["range_pct"] for row in done if row["range_pct"] is not None]),
        "max_range": max(done, key=lambda row: row["range"]) if done else None,
        "min_range": min(done, key=lambda row: row["range"]) if done else None,
        "year_high": max((row["high"] for row in done), default=None),
        "year_low": min((row["low"] for row in done), default=None),
        "last_range_percentile": (round(sum(1 for r in ranges if r <= last["range"]) / len(ranges) * 100)
                                  if last and ranges else None),
    }
    tested = [row for row in done if row.get("forecast")]
    errors = [row["forecast"] - row["range"] for row in tested]
    backtest = {
        "days": len(tested),
        "mae": avg([abs(e) for e in errors]),
        "bias": avg(errors),
        "coverage_80": (round(sum(1 for row in tested if row["forecast_lo"] <= row["range"] <= row["forecast_hi"])
                              / len(tested) * 100) if tested else None),
    }
    forecast = None
    if nxt:
        forecast = {"date": all_rows[-1]["date"] if all_partial else "next", "range": nxt[0], "lo": nxt[1], "hi": nxt[2],
                    "ref_close": completed[-1]["close"] if completed else None, "model": "HAR(1,5,22) 對數"}
    return {"rows": rows, "partial": partial, "summary": summary, "forecast": forecast, "backtest": backtest,
            "_completed": completed, "_har": har}


FUTU_FORECAST_DIR = "futu/forecast"
FUTU_FORECAST_KEEP = 1000


def futu_forecast_file(symbol):
    return f"{FUTU_FORECAST_DIR}/{ARCHIVE_SAFE_RE.sub('_', symbol)}.json"


def futu_forecast_log(symbol, bars, now=None):
    """目前交易日的第一包交易日 K 到達時，若開市前沒記到預測，補記一次（之後不改）。回傳警告清單。"""
    today = futu_session_today(now, symbol)
    if not any(str(bar.get("time_key", ""))[:10] == today for bar in bars):
        return []
    try:
        futu_forecast_record(symbol, today)
        return []
    except StorageError as exc:
        log_event(f"⚠️ [波幅預測紀錄失敗] {exc}", severity="WARNING", component="futu")
        return ["波幅預測紀錄失敗（下一包會再試）"]


def futu_forecast_track(log, rows):
    """實時紀錄對照實際：只算已完結的交易日。"""
    actual = {row["date"]: row["range"] for row in rows}
    by_date = {row["date"]: row for row in rows}
    pairs = [(e, actual[e["date"]]) for e in log if isinstance(e, dict) and e.get("date") in actual]
    if not pairs:
        return {"days": 0, "entries": [e for e in log if isinstance(e, dict)][-10:]}
    errs = [e["range"] - a for e, a in pairs]
    out = {"days": len(pairs), "mae": round(sum(abs(x) for x in errs) / len(errs), 1),
           "bias": round(sum(errs) / len(errs), 1),
           "coverage_80": round(sum(1 for e, a in pairs if e["lo"] <= a <= e["hi"]) / len(pairs) * 100),
           "entries": [e for e in log if isinstance(e, dict)][-10:]}
    hl = [(e, by_date[e["date"]]) for e, _ in pairs if e.get("high") is not None]     # [R99] 高低位
    if hl:
        out.update(hl_days=len(hl),
                   high_mae=round(sum(abs(e["high"] - row["high"]) for e, row in hl) / len(hl), 1),
                   low_mae=round(sum(abs(e["low"] - row["low"]) for e, row in hl) / len(hl), 1))
    return out


# ---- 高低位預測與四個時點的檢討  [R99] ----------------------------------------
HL_MIN_DAYS = 120                               # 估高低位比例至少要這麼多天的逐日前推預測
HL_BAND_Q = 0.02                                # [R119] 高位／低位預計範圍的分位（2%／98% → 每邊約 96%、兩邊同時約 92%）
HL_BAND_ZH = "二十次有十九次落在這裡"            # 白話（每邊）
HL_BAND_Q_PERIOD = 0.01                         # [R123] 本週／本月用 1%／99% 分位（段數少，約等於歷史極值）
HL_OK_PCT_BY = {"day": 1.0, "week": 2.0, "month": 4.0}   # [R125][R126] 實際與預測相差這個百分比以內才算 ✓


def _hl_band_q(kind):
    return HL_BAND_Q if kind == "day" else HL_BAND_Q_PERIOD
FUTU_CALENDAR_FILE = "futu/calendar/HK.json"
FUTU_REVIEW_DIR = "futu/reviews"
FUTU_REVIEW_KEEP = 2000
WEEKDAY_ZH = "一二三四五六日"
REVIEW_KINDS = {                                # 種類：(圖示, 標題, 截止時間)
    "noon": ("🕛", "午市收市檢討", "12:00"),
    "close": ("🕟", "日市收市檢討", "16:30"),
    "night": ("🌙", "全日收市檢討（日市＋夜市）", None),
}


def futu_review_file(symbol):
    return f"{FUTU_REVIEW_DIR}/{ARCHIVE_SAFE_RE.sub('_', symbol)}.json"


def futu_calendar_save(cal):
    """{'from', 'to', 'days': [...]} → futu/calendar/HK.json（內容沒變就不寫）。回傳警告清單。"""
    days = sorted({d for d in (cal.get("days") or []) if isinstance(d, str) and ARCHIVE_DATE_RE.match(d)})
    start, end = str(cal.get("from", "")), str(cal.get("to", ""))
    if not (ARCHIVE_DATE_RE.match(start) and ARCHIVE_DATE_RE.match(end)):
        return []
    new = {"market": "HK", "from": start, "to": end, "days": days}

    def mutate(existing):
        old = {k: existing.get(k) for k in new} if isinstance(existing, dict) else {}
        return (None, 0) if old == new else ({**new, "updated_utc": fmt_utc()}, 1)

    try:
        gcs_update(FUTU_CALENDAR_FILE, mutate, default_factory=dict)
        return []
    except StorageError as exc:
        log_event(f"⚠️ [交易日曆寫入失敗] {exc}", severity="WARNING", component="futu")
        return ["交易日曆寫入失敗"]


def futu_trading_day(day, calendar):
    """日曆涵蓋的日子照日曆；沒涵蓋（腳本未更新）就把週一至五當交易日。"""
    if isinstance(calendar, dict) and str(calendar.get("from", "9")) <= day <= str(calendar.get("to", "")):
        return day in set(calendar.get("days") or [])
    return datetime.strptime(day, "%Y-%m-%d").weekday() < 5


def futu_session_of(time_key, symbol=None):
    """5 分 K 時間（當地時間）→ 交易日（HK：09:00 前算前一天；US：18:00 起算下一天）。"""
    t = datetime.strptime(str(time_key)[:19], "%Y-%m-%d %H:%M:%S")
    return (t + timedelta(hours=futu_market(symbol)["shift"])).strftime("%Y-%m-%d")


def futu_day_forecast(completed, target, symbol=None):
    """completed：target 之前已完結的交易日。回傳波幅與高位／低位預測；數據不足 → None。
    高位 = 昨收 + a×R̂，低位 = 昨收 − b×R̂；a、b = 過去每天（高−昨收）÷R̂、（昨收−低）÷R̂ 的中位數（逐日前推），
    預計範圍取同一組比例的 HL_BAND_Q／1−HL_BAND_Q 分位（R119 起 2%／98%）。回測見 research/hsi_futures_range/RESULTS.md。"""
    har = har_forecasts(completed, symbol=symbol)
    nxt = har.get(len(completed))
    if not nxt:
        return None
    rng, lo, hi = nxt
    ref = completed[-1]["close"]
    out = {"date": target, "range": rng, "lo": lo, "hi": hi, "ref_close": ref,
           "model": "HAR(1,5,22) 對數", "days_used": len(completed)}
    past = [har[i][0] for i in range(max(0, len(completed) - PAPER_GATE_LOOKBACK), len(completed)) if i in har]
    if len(past) >= PAPER_GATE_MIN_DAYS:                              # [R118] 波幅開閘：今日 R̂ ÷ 過去 250 日 R̂ 中位
        med = _quantile(sorted(past), 0.5)
        out.update(rhat_med250=round(med, 1), gate_ratio=round(rng / med, 3), gate_open=bool(rng >= PAPER_GATE_TH * med))
    ups, downs = [], []
    for i, row in enumerate(completed):
        f = har.get(i)
        if f and row.get("prev_close"):
            ups.append((row["high"] - row["prev_close"]) / f[0])
            downs.append((row["prev_close"] - row["low"]) / f[0])
    if len(ups) >= HL_MIN_DAYS:
        su, sd = sorted(ups), sorted(downs)
        q = HL_BAND_Q
        out.update(high=round(ref + _quantile(su, 0.5) * rng), high_lo=round(ref + _quantile(su, q) * rng),
                   high_hi=round(ref + _quantile(su, 1 - q) * rng), low=round(ref - _quantile(sd, 0.5) * rng),
                   low_lo=round(ref - _quantile(sd, 1 - q) * rng), low_hi=round(ref - _quantile(sd, q) * rng), band_q=q,
                   high_edge95=round(ref + _quantile(su, 0.95) * rng),            # [R116] 九成日範圍邊（紙上交易止蝕）
                   low_edge95=round(ref - _quantile(sd, 0.95) * rng))
    return out


def futu_series_rows(symbol):
    series = gcs_read_json(futu_daily_file(symbol), [])
    return futu_range_rows(sorted((b for b in series if isinstance(b, dict)),
                                  key=lambda b: str(b.get("time_key", ""))))


def futu_logged_forecast(symbol, day):
    log = gcs_read_json(futu_forecast_file(symbol), [])
    return next((e for e in reversed(log if isinstance(log, list) else [])
                 if isinstance(e, dict) and e.get("date") == day), None)


def futu_forecast_record(symbol, target):
    """記下 target 那天開始前的預測（每天一次、之後不改）。已有就回傳舊的；數據不足 → None。"""
    old = futu_logged_forecast(symbol, target)
    if old:
        return old
    completed = [row for row in futu_series_rows(symbol) if row["date"] < target]
    fc = futu_day_forecast(completed, target, symbol)
    if not fc:
        return None
    fc["made_utc"] = fmt_utc()

    def mutate(existing):
        items = [e for e in (existing if isinstance(existing, list) else []) if isinstance(e, dict)]
        if any(e.get("date") == target for e in items):
            return None, len(items)
        items = sorted(items + [fc], key=lambda e: e["date"])[-FUTU_FORECAST_KEEP:]
        return items, len(items)

    gcs_update(futu_forecast_file(symbol), mutate, default_factory=list)
    log_event(f"🔮 [波幅預測] {symbol} {target} HAR {fc['range']:,.0f} 點（80%：{fc['lo']:,.0f}–{fc['hi']:,.0f}）"
              + (f" 高 {fc['high']:,} 低 {fc['low']:,}" if fc.get("high") is not None else ""),
              component="futu", symbol=symbol)
    return futu_logged_forecast(symbol, target) or fc


def futu_session_5m(symbol, day):
    """某交易日的 5 分 K（HK：日市＋當晚夜市，含翌日凌晨；US：前一天 18:00 起），只取有成交的，依時間排序。"""
    bars = []
    for d in _session_archive_days(day):                            # [R130] 前一天、當天、翌日三檔（封存按當地日期分）
        bars += [b for b in gcs_read_json(archive_blob_name("futu_k_5m", symbol, d), []) if isinstance(b, dict)]
    out = {b["time_key"]: b for b in bars if b.get("time_key") and to_float(b.get("volume"))
           and futu_session_of(b["time_key"], symbol) == day}
    return [out[k] for k in sorted(out)]


def _session_archive_days(day):
    """[R130] 一個交易日的 5 分／15 分 K 可能落在哪幾個封存日期（HK 當天與翌日凌晨；US 前一天晚上與當天）。"""
    d = datetime.strptime(day, "%Y-%m-%d")
    return [(d + timedelta(days=k)).strftime("%Y-%m-%d") for k in (-1, 0, 1)]


def _day_label(day):
    d = datetime.strptime(day, "%Y-%m-%d")
    return f"{d.month}-{d.day:02d}（{WEEKDAY_ZH[d.weekday()]}）"


def _ohlc(bars):
    return (bars[0]["open"], max(b["high"] for b in bars), min(b["low"] for b in bars), bars[-1]["close"])


def _level_line(name, actual, fc, band_lo, band_hi, upper, final):
    """高位（upper=True）／低位的比較句。final：全日收市，報誤差與是否在預計範圍。"""
    if final:
        ok = band_lo <= actual <= band_hi
        return (f"{name} {actual:,.0f}，預測 {fc:,.0f}（誤差 {actual - fc:+,.0f}），"
                f"{'✅ 在' if ok else '❌ 不在'} 預計範圍 {band_lo:,.0f}–{band_hi:,.0f}")
    beyond = actual >= fc if upper else actual <= fc
    edge = band_hi if upper else band_lo
    out_of_band = actual > band_hi if upper else actual < band_lo
    if beyond:
        return (f"{name} {actual:,.0f}：已{'越過' if upper else '跌穿'}預測 {fc:,.0f}"
                + (f"，並超出預計範圍（{edge:,.0f}）" if out_of_band else f"（預計範圍到 {edge:,.0f}）"))
    return f"{name} {actual:,.0f}：未到預測 {fc:,.0f}（差 {abs(fc - actual):,.0f} 點）"


def futu_preopen_text(fc, day, contract, summary, peak=None, symbol=None):
    m = futu_market(symbol)                                                # [R133] 市場名稱與時段文字
    lines = [f"📏{FENGYANG_TAG}{m['zh']} {_day_label(day)} 開市前預測",
             f"參考：上個交易日收市 {fc['ref_close']:,.0f}" + (f"（{contract}）" if contract else ""),
             f"全日波幅（{m['session_zh']}）：約 {fc['range']:,.0f} 點（80%：{fc['lo']:,.0f}–{fc['hi']:,.0f}）"]
    if fc.get("gate_ratio") is not None:                                # [R118]
        lines.append(f"波幅開閘：{_paper_gate_text(fc)}（過去 {PAPER_GATE_LOOKBACK} 日 R̂ 中位 {fc['rhat_med250']:,.0f} 點；紙上交易今日張數）")
    if fc.get("high") is not None:
        lines += [f"高位：約 {fc['high']:,.0f}（預計範圍 {fc['high_lo']:,.0f}–{fc['high_hi']:,.0f}）",
                  f"低位：約 {fc['low']:,.0f}（預計範圍 {fc['low_lo']:,.0f}–{fc['low_hi']:,.0f}，{HL_BAND_ZH}）"]
    if summary:
        lines.append(f"近 20 日平均波幅 {summary.get('avg_range_20') or 0:,.0f} 點；"
                     f"模型過去一年平均誤差 ±{summary.get('bt_mae') or 0:,.0f} 點")
    lines += peak or []
    lines.append("統計估計，不是交易建議。")
    return "\n".join(lines)


def futu_review(kind, day, fc, bars, track=None, peak=None, symbol=None):
    """四個時點中的三個檢討；沒有這一天的 K 線（休市）→ None。[R133] 截止時間、標題、分段按市場（MARKETS['reviews']）。"""
    m = futu_market(symbol)
    icon, title, cut = m["reviews"][kind]
    seg = [b for b in bars if b["time_key"] <= f"{day} {cut}:00"] if cut else bars
    if not seg:
        return None
    o, h, l, c = _ohlc(seg)
    rng = h - l
    label = m["review_label"][kind]
    lines = [f"{icon}{FENGYANG_TAG}{m['zh']} {_day_label(day)} {title}",
             f"{label}：開 {o:,.0f}　高 {h:,.0f}　低 {l:,.0f}　收 {c:,.0f}"]
    if kind == "night":
        split, zh_a, zh_b = m["night_split"]
        day_seg = [b for b in bars if b["time_key"] <= f"{day} {split}:00"]
        night_seg = [b for b in bars if b["time_key"] > f"{day} {split}:00"]
        if day_seg and night_seg:
            lines.append(f"{zh_a} 高 {max(b['high'] for b in day_seg):,.0f} 低 {min(b['low'] for b in day_seg):,.0f}；"
                         f"{zh_b} 高 {max(b['high'] for b in night_seg):,.0f} 低 {min(b['low'] for b in night_seg):,.0f}")
    numbers = {"open": o, "high": h, "low": l, "close": c, "range": rng, "bars": len(seg)}
    if fc:
        if kind == "night":
            ok = fc["lo"] <= rng <= fc["hi"]
            lines.append(f"全日波幅 {rng:,.0f} 點，預測 {fc['range']:,.0f}（誤差 {rng - fc['range']:+,.0f}），"
                         f"{'✅ 在' if ok else '❌ 不在'} 80% 區間 {fc['lo']:,.0f}–{fc['hi']:,.0f}")
            numbers.update(range_error=round(rng - fc["range"], 1), range_in_band=ok)
        else:
            lines.append(f"波幅 {rng:,.0f} 點，已走全日預測 {fc['range']:,.0f} 的 {rng / fc['range'] * 100:.0f}%")
            numbers["used_pct"] = round(rng / fc["range"] * 100, 1)
        if fc.get("high") is not None:
            final = kind == "night"
            lines.append(_level_line("高位", h, fc["high"], fc["high_lo"], fc["high_hi"], True, final))
            lines.append(_level_line("低位", l, fc["low"], fc["low_lo"], fc["low_hi"], False, final))
            if final:
                numbers.update(high_error=round(h - fc["high"], 1), low_error=round(l - fc["low"], 1))
    else:
        lines.append(f"波幅 {rng:,.0f} 點（這一天沒有開市前預測紀錄）")
    if kind == "night" and track and track.get("days"):
        tail = (f"；高位 ±{track['high_mae']:,.0f}、低位 ±{track['low_mae']:,.0f}" if track.get("hl_days") else "")
        lines.append(f"實時紀錄 {track['days']} 天：波幅誤差 ±{track['mae']:,.0f}，命中 {track['coverage_80']}%{tail}")
    lines += peak or []
    lines.append("統計估計，不是交易建議。")
    return {"date": day, "kind": kind, "made_utc": fmt_utc(), "text": "\n".join(lines), **numbers}


def futu_review_save(symbol, review):
    def mutate(existing):
        items = [e for e in (existing if isinstance(existing, list) else []) if isinstance(e, dict)
                 and not (e.get("date") == review["date"] and e.get("kind") == review["kind"])]
        items = sorted(items + [review], key=lambda e: (e["date"], list(REVIEW_KINDS).index(e["kind"])))
        return items[-FUTU_REVIEW_KEEP:], len(items)
    gcs_update(futu_review_file(symbol), mutate, default_factory=list)


def futu_report(symbol, kind, now=None):
    """GitHub 排程呼叫：回 {'status': ok|skip, 'text': ...}。"""
    market = futu_market(symbol)                                      # [R127]
    now_hk = (now or datetime.now(timezone.utc)).astimezone(market["tz"])
    hhmm = now_hk.strftime("%H:%M")
    rows = futu_series_rows(symbol)
    snap = read_futu_snapshot(symbol)
    contract = str(snap.get("source") or "").partition(":")[2] if isinstance(snap, dict) else ""
    if kind == "preopen":
        day = futu_session_today(now, symbol) if not market["calendar"] else now_hk.strftime("%Y-%m-%d")
        if not futu_trading_day(day, gcs_read_json(FUTU_CALENDAR_FILE, {}) if market["calendar"] else {}):
            return {"status": "skip", "reason": f"{day} 不是交易日"}
        if market["preopen"][0] <= hhmm < market["preopen"][1]:
            fc = futu_forecast_record(symbol, day)
        else:                                       # 不在時段內只預覽、不記錄（前一天夜市可能未收）
            fc = futu_logged_forecast(symbol, day) or futu_day_forecast([r for r in rows if r["date"] < day], day, symbol)
        if not fc:
            return {"status": "skip", "reason": f"已完結交易日不足 {HAR_MIN_DAYS} 天"}
        stats = futu_range_stats([dict(time_key=r["date"] + " 00:00:00", **{k: r[k] for k in
                                  ("open", "high", "low", "close", "volume", "source")}) for r in rows if r["date"] < day], day, symbol)
        summary = {"avg_range_20": stats["summary"].get("avg_range_20"), "bt_mae": stats["backtest"].get("mae")}
        return {"status": "ok", "kind": kind, "date": day, "forecast": fc,
                "text": futu_preopen_text(fc, day, contract, summary, futu_peak_lines(symbol, now) + futu_paper_lines(symbol), symbol)}
    if kind not in REVIEW_KINDS:
        return {"status": "error", "reason": "report 只接受 preopen、noon、close、night"}
    day = futu_session_today(now, symbol)
    bars = futu_session_5m(symbol, day)
    fc = futu_logged_forecast(symbol, day)
    log = gcs_read_json(futu_forecast_file(symbol), [])
    done = [r for r in rows if r["date"] <= day] if kind == "night" else [r for r in rows if r["date"] < day]
    track = futu_forecast_track(log if isinstance(log, list) else [], done) if kind == "night" else None
    review = futu_review(kind, day, fc, bars, track,
                         futu_peak_lines(symbol, now) + futu_paper_lines(symbol, bars[-1]["close"] if bars else None), symbol)
    if not review:
        return {"status": "skip", "reason": f"{day} 沒有 5 分 K（休市或推送停了）"}
    futu_review_save(symbol, review)
    return {"status": "ok", **review}


# ---- 高低位是否已出現：A 耗盡回落、B 機率法、C 時間點  [R101] ----------------------
# 回測（research/hsi_futures_range/HIGH_LOW_IN_REPORT.md，2023-12 至 2026-10 的 15 分 K）：
# B 在日、週、月都校準良好（準確率 ≈ 1 − p）；A、C 準確率 82–100%，但只在約四成的段會觸發。
PEAK_A = (0.8, 0.5)                              # 已走 ≥ 0.8×R̂ 且回落 ≥ 0.5×R̂
PEAK_B = 0.05                                    # 再創新高（低）機率 < 5%
PEAK_C_BETA = 0.4                                # 到時間點時回落 ≥ 0.4×R̂
PEAK_C_CUT = {"day": "16:30", "week": 4, "month": 15}   # 日 16:30；週第 4 個、月第 15 個交易日收市
PEAK_KINDS = ("day", "week", "month")
PEAK_ZH = {"day": "今日", "week": "本週", "month": "本月"}
PEAK_STRAT_ZH = {"A": "A 耗盡回落", "B": "B 機率法", "C": "C 時間點"}
# 週、月預測波幅 = 第一天 HAR 預測 × √交易日數 × 比例；比例取 2023-12 至 2026-09 實際 ÷ 預測 的 10%／50%／90% 分位
# （逐段前推回測：週 MAE 312 點、80% 區間命中 79%（130 週）；月 MAE 763 點、命中 71%（21 個月））
PERIOD_RANGE_RATIO = {"week": (0.627, 0.957, 1.537), "month": (0.665, 1.038, 1.671)}


def _period_ratio(symbol, kind):
    """[R231] 週／月波幅 ÷（日 R̂ × √交易日數）的 10%／50%／90% 分位：市場有自己嘅校準就用（ES／NQ），否則用恒指嘅 PERIOD_RANGE_RATIO。"""
    return ((futu_market(symbol).get("period_ratio") or {}) if symbol else {}).get(kind) or PERIOD_RANGE_RATIO[kind]
FUTU_SIGNAL_DIR = "futu/signals"
FUTU_SIGNAL_KEEP = 3000
# 各 15 分鐘時段佔一個交易日變異的比例（2025-09 至 2026-10 的 250 個交易日估；鍵是 K 線結束時間）
PEAK_PROFILE_15M = {
    "09:30": 0.0609,
    "09:45": 0.13309,
    "10:00": 0.04394,
    "10:15": 0.0399,
    "10:30": 0.03277,
    "10:45": 0.02775,
    "11:00": 0.02391,
    "11:15": 0.0185,
    "11:30": 0.01814,
    "11:45": 0.01386,
    "12:00": 0.00612,
    "13:15": 0.03183,
    "13:30": 0.0177,
    "13:45": 0.01765,
    "14:00": 0.0181,
    "14:15": 0.01493,
    "14:30": 0.00984,
    "14:45": 0.01133,
    "15:00": 0.00723,
    "15:15": 0.01311,
    "15:30": 0.00881,
    "15:45": 0.00669,
    "16:00": 0.00599,
    "16:15": 0.00898,
    "16:30": 0.00668,
    "17:15": 0.01056,
    "17:30": 0.0203,
    "17:45": 0.00474,
    "18:00": 0.00459,
    "18:15": 0.0063,
    "18:30": 0.00373,
    "18:45": 0.00447,
    "19:00": 0.0026,
    "19:15": 0.03589,
    "19:30": 0.00484,
    "19:45": 0.00474,
    "20:00": 0.00391,
    "20:15": 0.00523,
    "20:30": 0.00723,
    "20:45": 0.01292,
    "21:00": 0.00526,
    "21:15": 0.00645,
    "21:30": 0.00528,
    "21:45": 0.02831,
    "22:00": 0.01787,
    "22:15": 0.0133,
    "22:30": 0.01029,
    "22:45": 0.0215,
    "23:00": 0.01764,
    "23:15": 0.02055,
    "23:30": 0.02087,
    "23:45": 0.01169,
    "00:00": 0.00949,
    "00:15": 0.00673,
    "00:30": 0.00794,
    "00:45": 0.00899,
    "01:00": 0.00561,
    "01:15": 0.00839,
    "01:30": 0.00756,
    "01:45": 0.00633,
    "02:00": 0.00499,
    "02:15": 0.00803,
    "02:30": 0.00435,
    "02:45": 0.0051,
    "03:00": 0.00769,
}
# 固定參數的回測準確率（B 用全部樣本；A、C 用後半段測試期）：期間/邊/策略
PEAK_ACCURACY = {
    "day/high/A": 0.912,
    "day/high/B": 0.958,
    "day/high/C": 0.897,
    "day/low/A": 0.923,
    "day/low/B": 0.949,
    "day/low/C": 0.931,
    "week/high/A": 0.971,
    "week/high/B": 0.95,
    "week/high/C": 1.0,
    "week/low/A": 0.941,
    "week/low/B": 0.957,
    "week/low/C": 1.0,
    "month/high/A": 0.818,
    "month/high/B": 0.97,
    "month/high/C": 0.833,
    "month/low/A": 0.818,
    "month/low/B": 1.0,
    "month/low/C": 0.9,
}
# [R130] ES（Dukascopy USA500 差價合約 15 分 K）：最近 250 個交易日各 15 分鐘時段的變異比例（鍵是 K 線結束時間，紐約時間；
# 交易日由前一天 18:00 起），research/us_futures/hl_signal_us.py 輸出 usa500_profile_15m.json。
PEAK_PROFILE_15M_US = {
    "18:15": 0.0173,
    "18:30": 0.00431,
    "18:45": 0.00632,
    "19:00": 0.00549,
    "19:15": 0.00427,
    "19:30": 0.00445,
    "19:45": 0.00411,
    "20:00": 0.00401,
    "20:15": 0.0111,
    "20:30": 0.00682,
    "20:45": 0.00783,
    "21:00": 0.00452,
    "21:15": 0.00589,
    "21:30": 0.00593,
    "21:45": 0.00404,
    "22:00": 0.00413,
    "22:15": 0.00413,
    "22:30": 0.00246,
    "22:45": 0.00291,
    "23:00": 0.00232,
    "23:15": 0.00268,
    "23:30": 0.00194,
    "23:45": 0.00291,
    "00:00": 0.00217,
    "00:15": 0.00393,
    "00:30": 0.00227,
    "00:45": 0.00283,
    "01:00": 0.00203,
    "01:15": 0.00351,
    "01:30": 0.00291,
    "01:45": 0.00434,
    "02:00": 0.00301,
    "02:15": 0.00424,
    "02:30": 0.00411,
    "02:45": 0.0042,
    "03:00": 0.00299,
    "03:15": 0.00844,
    "03:30": 0.00665,
    "03:45": 0.00507,
    "04:00": 0.00412,
    "04:15": 0.00964,
    "04:30": 0.00962,
    "04:45": 0.00529,
    "05:00": 0.00465,
    "05:15": 0.00625,
    "05:30": 0.00482,
    "05:45": 0.0047,
    "06:00": 0.00429,
    "06:15": 0.00664,
    "06:30": 0.00359,
    "06:45": 0.00517,
    "07:00": 0.00447,
    "07:15": 0.07432,
    "07:30": 0.01147,
    "07:45": 0.00864,
    "08:00": 0.00597,
    "08:15": 0.00847,
    "08:30": 0.009,
    "08:45": 0.01777,
    "09:00": 0.00916,
    "09:15": 0.00841,
    "09:30": 0.00823,
    "09:45": 0.05023,
    "10:00": 0.04859,
    "10:15": 0.03597,
    "10:30": 0.0301,
    "10:45": 0.03084,
    "11:00": 0.02757,
    "11:15": 0.02324,
    "11:30": 0.02968,
    "11:45": 0.02147,
    "12:00": 0.01702,
    "12:15": 0.01423,
    "12:30": 0.01655,
    "12:45": 0.01768,
    "13:00": 0.01201,
    "13:15": 0.01823,
    "13:30": 0.01766,
    "13:45": 0.01581,
    "14:00": 0.01127,
    "14:15": 0.01519,
    "14:30": 0.01191,
    "14:45": 0.01579,
    "15:00": 0.01656,
    "15:15": 0.01505,
    "15:30": 0.01798,
    "15:45": 0.01456,
    "16:00": 0.02379,
    "16:15": 0.01373,
}
# [R130] ES 的回測準確率（hl_signal_us.py，2018-07 至 2026-10 後半段；A 0.8／0.5、B 5%、C 16:00／第 4 天／第 15 天 0.4R̂）
PEAK_ACCURACY_US = {
    "day/high/A": 0.87,
    "day/high/B": 0.965,
    "day/high/C": 0.998,
    "day/low/A": 0.854,
    "day/low/B": 0.951,
    "day/low/C": 0.998,
    "week/high/A": 0.811,
    "week/high/B": 0.916,
    "week/high/C": 0.923,
    "week/low/A": 0.829,
    "week/low/B": 0.927,
    "week/low/C": 0.964,
    "month/high/A": 0.667,
    "month/high/B": 0.833,
    "month/high/C": 1.0,
    "month/low/A": 0.829,
    "month/low/B": 0.938,
    "month/low/C": 0.97,
}
PEAK_PROFILE_BY = {"HK": PEAK_PROFILE_15M, "US": PEAK_PROFILE_15M_US}
PEAK_ACCURACY_BY = {"HK": PEAK_ACCURACY, "US": PEAK_ACCURACY_US}


def futu_signal_file(symbol):
    return f"{FUTU_SIGNAL_DIR}/{ARCHIVE_SAFE_RE.sub('_', symbol)}.json"


def _session_minutes(time_key, symbol=None):
    """交易日內的分鐘數（HK：09:00 = 0，翌日 03:00 = 1080；US：18:00 = 0，翌日 17:00 = 1380）。[R130] 起點由市場決定。"""
    t = str(time_key)[11:16] if len(str(time_key)) > 5 else str(time_key)
    return ((int(t[:2]) - futu_market(symbol)["start_hour"]) % 24) * 60 + int(t[3:5])


def peak_remaining_share(time_key, symbol=None):
    """這根 K 線收市後，當天還剩的變異比例（按 15 分鐘時段比例，時段內按時間攤分）。[R130] 比例表按市場。"""
    t = _session_minutes(time_key, symbol)
    total = 0.0
    for slot, share in PEAK_PROFILE_BY[futu_market(symbol)["key"]].items():
        end = _session_minutes(slot, symbol)
        if end > t:
            total += share * min(1.0, (end - t) / 15)
    return total


def _peak_key(day, kind):
    if kind == "day":
        return day
    d = datetime.strptime(day, "%Y-%m-%d")
    if kind == "week":
        y, w, _ = d.isocalendar()
        return f"{y}-W{w:02d}"
    return day[:7]


def _peak_future_days(today, kind, calendar):
    """這段時間在 today 之後還有哪些交易日（交易日曆；沒涵蓋就把週一至五當交易日）。"""
    if kind == "day":
        return []
    out, d = [], datetime.strptime(today, "%Y-%m-%d")
    for _ in range(31):
        d += timedelta(days=1)
        day = d.strftime("%Y-%m-%d")
        if _peak_key(day, kind) != _peak_key(today, kind):
            break
        if futu_trading_day(day, calendar):
            out.append(day)
    return out


def futu_peak_status(symbol, now=None):
    """今日／本週／本月的高位、低位是否已出現：三個策略的現況。數據不足 → None。"""
    now = now or datetime.now(timezone.utc)
    market = futu_market(symbol)                                      # [R127]
    now_hk = now.astimezone(market["tz"])
    today = futu_session_today(now, symbol)
    rows = futu_series_rows(symbol)
    completed = [r for r in rows if r["date"] < today]
    if len(completed) < HAR_MIN_DAYS:
        return None
    har = har_forecasts(completed, symbol=symbol)
    nxt = har.get(len(completed))
    if not nxt:
        return None
    fc_by_date = {completed[i]["date"]: v[0] for i, v in har.items() if i < len(completed)}
    fc_today, ref = nxt[0], completed[-1]["close"]
    calendar = gcs_read_json(FUTU_CALENDAR_FILE, {}) if market["calendar"] else {}
    bars = futu_session_5m(symbol, today)
    trading_today = bool(bars) or futu_trading_day(today, calendar)
    ended = futu_session_end_passed(today, now, symbol)
    price = bars[-1]["close"] if bars else ref
    rem_today = 0.0 if (ended or not trading_today) else (peak_remaining_share(bars[-1]["time_key"], symbol) if bars else 1.0)
    sigma_day = fc_today / 1.596 / ref
    out = {"today": today, "asof": bars[-1]["time_key"] if bars else None, "price": price, "periods": {}}
    for kind in PEAK_KINDS:
        key = _peak_key(today, kind)
        prior = [r for r in completed if _peak_key(r["date"], kind) == key] if kind != "day" else []
        sessions = [r["date"] for r in prior] + ([today] if trading_today else [])
        highs = [r["high"] for r in prior] + [b["high"] for b in bars]
        lows = [r["low"] for r in prior] + [b["low"] for b in bars]
        if not sessions or not highs:
            continue
        future = _peak_future_days(today, kind, calendar)
        n = len(sessions) + len(future)
        r_first = fc_today if sessions[0] == today else fc_by_date.get(sessions[0])
        if not r_first:
            continue
        big_r = r_first * math.sqrt(n)
        rem = rem_today + len(future)
        hs, ls = max(highs), min(lows)
        # C：到時間點時的高低與收市
        cut = market["c_cut_day"] if kind == "day" else PEAK_C_CUT[kind]      # [R130] 日的時間點按市場
        c_state = None                                             # None = 未到
        if kind == "day":
            upto = [b for b in bars if b["time_key"] <= f"{today} {cut}:00"]
            if bars and bars[-1]["time_key"] >= f"{today} {cut}:00" and upto:
                c_state = (max(b["high"] for b in upto), min(b["low"] for b in upto), upto[-1]["close"])
        else:
            done = [(r["high"], r["low"], r["close"]) for r in prior]
            if ended and bars:
                done.append((max(b["high"] for b in bars), min(b["low"] for b in bars), bars[-1]["close"]))
            if len(done) >= cut:
                first = done[:cut]
                c_state = (max(x[0] for x in first), min(x[1] for x in first), first[-1][2])
        period = {"key": key, "sessions_done": len(prior) + (1 if ended and trading_today else 0), "sessions": n,
                  "R": round(big_r, 1), "over": rem <= 0, "range": round(hs - ls, 1), "first": sessions[0],
                  "rem": round(rem, 3), "r_today": round(fc_today, 1), "price": price}      # [R124] 給最新預測用
        if kind in PERIOD_RANGE_RATIO:                                # [R103] 週、月的預測波幅（已校準；[R231] 按市場）
            q10, q50, q90 = _period_ratio(symbol, kind)
            period["forecast"] = {"range": round(big_r * q50), "lo": round(big_r * q10), "hi": round(big_r * q90)}
        for side in ("high", "low"):
            ext = hs if side == "high" else ls
            dist = (hs - price) if side == "high" else (price - ls)
            if rem <= 0:
                prob = 0.0
            else:
                sig = sigma_day * math.sqrt(rem) * price
                prob = math.erfc(dist / sig / math.sqrt(2)) if dist > 0 and sig > 0 else 1.0
            c_ok = None
            if c_state:
                c_dist = (c_state[0] - c_state[2]) if side == "high" else (c_state[2] - c_state[1])
                c_ok = c_dist >= PEAK_C_BETA * big_r
            period[side] = {"ext": ext, "dist": round(dist, 1), "prob": round(prob, 4),
                            "A": (hs - ls) >= PEAK_A[0] * big_r and dist >= PEAK_A[1] * big_r,
                            "B": dist > 0 and prob < PEAK_B, "C": c_ok}
        out["periods"][kind] = period
    return out


def _peak_acc(symbol, key):
    """[R130] 回測準確率按市場（HK：high_low_in.py；US：research/us_futures/hl_signal_us，ES 後半段）。"""
    return PEAK_ACCURACY_BY[futu_market(symbol)["key"]].get(key)


def _peak_signal_text(kind, side, strat, period, s, price, symbol=None):
    zh = "高位" if side == "high" else "低位"
    acc = _peak_acc(symbol, f"{kind}/{side}/{strat}")
    lines = [f"⚠️{FENGYANG_TAG}{futu_market(symbol)['zh']} {PEAK_ZH[kind]}{zh}可能已出現｜{PEAK_STRAT_ZH[strat]}",
             f"{PEAK_ZH[kind]}{zh} {s['ext']:,.0f}，現價 {price:,.0f}（離{zh} {s['dist']:,.0f} 點）",
             f"B 機率法：之後再創新{'高' if side == 'high' else '低'}的機率 {s['prob'] * 100:.0f}%"]
    if acc is not None:
        lines.append(f"回測：這類通知 {acc:.0%} 準確（{ {'day': '交易日', 'week': '週', 'month': '月'}[kind]}{zh}，{PEAK_STRAT_ZH[strat]}）")
    lines.append("統計判斷，不是交易建議。")
    return "\n".join(lines)


def _peak_both_text(kind, strat, hi, lo, price, symbol=None):
    """[R198] 同一段、同一策略、同一輪高位低位一齊觸發 → 合併成一則（使用者 10-16：兩個訊息變一個，加埋解釋）。"""
    zh_kind = {"day": "交易日", "week": "週", "month": "月"}[kind]
    acc_h, acc_l = _peak_acc(symbol, f"{kind}/high/{strat}"), _peak_acc(symbol, f"{kind}/low/{strat}")
    lines = [f"⚠️{FENGYANG_TAG}{futu_market(symbol)['zh']} {PEAK_ZH[kind]}高位、低位都可能已出現｜{PEAK_STRAT_ZH[strat]}",
             f"{PEAK_ZH[kind]}範圍 {lo['ext']:,.0f}–{hi['ext']:,.0f}（高低差 {hi['ext'] - lo['ext']:,.0f} 點），現價 {price:,.0f}"
             f"（離高位 {hi['dist']:,.0f} 點、離低位 {lo['dist']:,.0f} 點）",
             f"意思：{PEAK_ZH[kind]}餘下時間大概率喺呢個範圍內上落。",
             f"B 機率法：之後再創新高的機率 {hi['prob'] * 100:.0f}%、再創新低的機率 {lo['prob'] * 100:.0f}%"]
    if acc_h is not None or acc_l is not None:
        lines.append("回測：這類通知" + "、".join(f"{zh_kind}{z} {a:.0%}" for z, a in (("高位", acc_h), ("低位", acc_l)) if a is not None)
                     + f" 準確（{PEAK_STRAT_ZH[strat]}）")
    lines.append(f"（{PEAK_STRAT_ZH[strat]}係同一個時間點分別判斷高位、低位，兩邊都離現價夠遠就會一齊出現，唔係矛盾。）")
    lines.append("統計判斷，不是交易建議。")
    return "\n".join(lines)


def _peak_merge_pairs(add, symbol):
    """[R198] 同一輪新觸發、同段同策略嘅高位＋低位：高位那則改用合併文字，低位那則標 merged_into（唔再單獨發）。"""
    by = {}
    for f in add:
        by.setdefault((f["kind"], f["key"], f["strat"]), {})[f["side"]] = f
    for (kind, _key, strat), sides in by.items():
        hi, lo = sides.get("high"), sides.get("low")
        if hi and lo:
            hi["text"] = _peak_both_text(kind, strat, hi, lo, hi["price"], symbol)
            hi["merged"] = lo["id"]
            lo["merged_into"] = hi["id"]
    return add


def futu_peak_update(symbol, now=None):
    """每包 5 分 K 到達時重算；任一策略第一次觸發就記一筆通知（同一段、同一邊、同一策略只記一次）。"""
    try:
        st = futu_peak_status(symbol, now)
        if not st:
            return []
        fresh = []
        for kind, per in st["periods"].items():
            if per["over"]:
                continue
            for side in ("high", "low"):
                s = per[side]
                for strat in ("A", "B", "C"):
                    if s[strat]:
                        fresh.append({"id": f"{kind}:{per['key']}:{side}:{strat}", "kind": kind, "key": per["key"],
                                      "side": side, "strat": strat, "asof": st["asof"], "price": st["price"],
                                      "ext": s["ext"], "dist": s["dist"], "prob": s["prob"], "made_utc": fmt_utc(),
                                      "sent": False, "text": _peak_signal_text(kind, side, strat, per, s, st["price"], symbol)})
        if not fresh:
            return []

        def mutate(existing):
            items = [e for e in (existing if isinstance(existing, list) else []) if isinstance(e, dict)]
            seen = {e.get("id") for e in items}
            add = [f for f in fresh if f["id"] not in seen]
            if not add:
                return None, 0
            _peak_merge_pairs(add, symbol)                           # [R198]
            return (items + add)[-FUTU_SIGNAL_KEEP:], len(add)

        added = gcs_update(futu_signal_file(symbol), mutate, default_factory=list)
        if added:
            log_event(f"⚠️ [高低位已出現] {symbol} 新通知 {added} 則", component="futu", symbol=symbol)
        return []
    except StorageError as exc:
        log_event(f"⚠️ [高低位判斷失敗] {exc}", severity="WARNING", component="futu")
        return ["高低位判斷失敗（下一包會再算）"]


def futu_signals_report(symbol, ack=None):
    """排程取未發的通知；ack=逗號分隔的 id → 標記已發。"""
    if ack:
        ids = {x for x in str(ack).split(",") if x}

        def mark(items):
            hit = 0
            for e in items:
                if isinstance(e, dict) and e.get("id") in ids and not e.get("sent"):
                    e["sent"], e["sent_utc"] = True, fmt_utc()
                    hit += 1
            return hit

        def mutate(existing):
            items = [e for e in (existing if isinstance(existing, list) else []) if isinstance(e, dict)]
            hit = mark(items)
            return (items, hit) if hit else (None, 0)

        def mutate_paper(existing):                                 # [R116] 紙上交易的通知放在狀態檔裡
            if not isinstance(existing, dict) or not existing.get("notices"):
                return None, 0
            hit = mark(existing["notices"])
            return (existing, hit) if hit else (None, 0)

        n = gcs_update(futu_signal_file(symbol), mutate, default_factory=list)
        if any(x.startswith("paper:") for x in ids):
            n += gcs_update(futu_paper_file(symbol), mutate_paper, default_factory=dict)
        if any(x.startswith("heng:") for x in ids):                  # [R142] 地載・衡
            n += dizai_heng_ack(symbol, ids)
        if any(x.startswith("que:") for x in ids):                   # [R143] 地載・缺
            n += dizai_heng_ack(symbol, ids, dizai_que_file(symbol))
        if any(x.startswith("tupo:") for x in ids):                  # [R146] 突破V
            n += dizai_heng_ack(symbol, ids, dizai_tupo_file(symbol))
        if any(x.startswith("dz:") for x in ids):                    # [R146] 穩60、進NQ
            n += dizai_heng_ack(symbol, ids, dizai_file(symbol))
        return {"status": "ok", "acked": n}
    items = gcs_read_json(futu_signal_file(symbol), [])
    pending = [{"id": e["id"], "text": e["text"]} for e in (items if isinstance(items, list) else [])
               if isinstance(e, dict) and not e.get("sent") and not e.get("merged_into")]       # [R198] 合併咗嘅低位唔單獨發
    paper = futu_paper_state(symbol)                                 # [R116]
    pending += [{"id": e["id"], "text": e["text"]} for e in (paper or {}).get("notices", [])
                if isinstance(e, dict) and not e.get("sent")]
    pending += dizai_heng_pending(symbol)                            # [R142]
    pending += dizai_heng_pending(symbol, dizai_que_file(symbol))    # [R143]
    pending += dizai_heng_pending(symbol, dizai_tupo_file(symbol))   # [R146]
    pending += dizai_heng_pending(symbol, dizai_file(symbol))        # [R146]
    return {"status": "ok", "signals": pending}


def futu_peak_lines(symbol, now=None, status=None, signals=None):
    """四次報告用：今日／本週／本月三個策略的現況（數據不足 → 空）。"""
    try:
        st = status if status is not None else futu_peak_status(symbol, now)
        sig = signals if signals is not None else gcs_read_json(futu_signal_file(symbol), [])
    except StorageError:
        return []
    if not st or not st["periods"]:
        return []
    fired = {e.get("id"): e for e in (sig if isinstance(sig, list) else []) if isinstance(e, dict)}
    lines = ["高低位是否已出現（A 耗盡回落｜B 再創新高機率｜C 時間點）"]
    for kind, per in st["periods"].items():
        parts = []
        for side in ("high", "low"):
            s, zh = per[side], ("高" if side == "high" else "低")

            def mark(strat):
                e = fired.get(f"{kind}:{per['key']}:{side}:{strat}")
                if not e:
                    return "—" if strat != "C" or s["C"] is not None else "未到"
                beyond = s["ext"] > e["ext"] if side == "high" else s["ext"] < e["ext"]
                return "❌已再創新" + zh if beyond else "✅"
            b_fired = " ✅" if fired.get(f"{kind}:{per['key']}:{side}:B") else ""
            parts.append(f"{zh} {s['ext']:,.0f}：A {mark('A')}｜B {s['prob'] * 100:.0f}%{b_fired}｜C {mark('C')}")
        tail = "（已結束）" if per["over"] else f"（已收市 {per['sessions_done']}／{per['sessions']} 個交易日）" if kind != "day" else ""
        lines.append(f"{PEAK_ZH[kind]}{tail} " + "；".join(parts))
    return lines


# ---- 日／週／月：過去每一次預測的誤差與命中率  [R104] ----------------------------
# 全部用逐日／逐段前推重算（只用當時已知的數據），日的部分有開市前實時紀錄就用紀錄（那是當天真正發出的預測）。
# 命中 = 實際落在 80% 區間內；理想命中率 ≈ 80%。週、月的比例（PERIOD_RANGE_RATIO）在這裡也逐段前推重估，
# 前 PERIOD_CAL_MIN 段只用來估比例、不計分。
ACC_SHOW = 7
PERIOD_CAL_MIN = 12
ROLL_MIN_SAMPLES = 30                           # [R124] 邊走邊改的比例至少要這麼多個（段 × 日）樣本
ROLL_BAND_Q = {"week": 0.02, "month": 0.05}     # [R124] 更新後範圍的分位（走到一半時：週 867 點寬／97%、月 1,647 點／96%）


def _acc_summary(recs, extra=(), ok_pct=1.0):
    done = [r for r in recs if r.get("hit") is not None]
    errs = [r["err"] for r in done]
    out = {"n": len(done), "hits": sum(1 for r in done if r["hit"]),
           "hit_rate": round(sum(1 for r in done if r["hit"]) / len(done) * 100) if done else None,
           "mae": round(sum(abs(e) for e in errs) / len(errs), 1) if errs else None,
           "bias": round(sum(errs) / len(errs), 1) if errs else None,
           "recent": done[-ACC_SHOW:]}
    out["recent_hits"] = sum(1 for r in out["recent"] if r["hit"])
    for key in extra:                                             # 日：波幅、高位、低位各自落在預計範圍的比率
        vals = [r[key] for r in recs if r.get(key) is not None]
        out[f"{key}_n"] = len(vals)
        out[f"{key}_rate"] = round(sum(vals) / len(vals) * 100) if vals else None
    for key in ("err_high", "err_low"):                           # [R109] 日：高位、低位平均差
        vals = [abs(r[key]) for r in done if r.get(key) is not None]
        if vals:
            out[key.replace("err", "mae")] = round(sum(vals) / len(vals), 1)
    hl = [r for r in done if r.get("err_high") is not None and r.get("high") and r.get("low")]
    if hl:                                                         # [R125] 高、低都在門檻內的比率（門檻按日／週／月）
        ok = [abs(r["err_high"]) / r["high"] * 100 <= ok_pct and abs(r["err_low"]) / r["low"] * 100 <= ok_pct for r in hl]
        out["within_n"] = len(ok); out["within_rate"] = round(sum(ok) / len(ok) * 100); out["ok_pct"] = ok_pct
        out["recent_within"] = sum(1 for r in out["recent"] if r.get("err_high") is not None and r.get("high")
                                   and abs(r["err_high"]) / r["high"] * 100 <= ok_pct and abs(r["err_low"]) / r["low"] * 100 <= ok_pct)
    return out


def futu_accuracy(completed, har, log=None, open_keys=None):
    """completed：已完結的交易日；har：har_forecasts(completed)；log：開市前實時紀錄；
    open_keys：{種類: 還沒結束的那段 key}，那段不計分。回傳 {day|week|month: 摘要＋records}。"""
    logged = {e["date"]: e for e in (log or []) if isinstance(e, dict) and e.get("date") and e.get("range")}
    open_keys = open_keys or {}
    day, ups, downs, closes, touch_chk = [], [], [], [], []
    for i, row in enumerate(completed):
        f = har.get(i)
        if not f or not row.get("prev_close"):
            continue
        rec = {"key": row["date"], "forecast": f[0], "lo": f[1], "hi": f[2], "live": False}
        if len(ups) >= HL_MIN_DAYS:
            ref = row["prev_close"]
            q = HL_BAND_Q
            rec.update(high=ref + _quantile(ups, 0.5) * f[0], low=ref - _quantile(downs, 0.5) * f[0],
                       high_lo=ref + _quantile(ups, q) * f[0], high_hi=ref + _quantile(ups, 1 - q) * f[0],
                       low_lo=ref - _quantile(downs, 1 - q) * f[0], low_hi=ref - _quantile(downs, q) * f[0])
        bisect.insort(ups, (row["high"] - row["prev_close"]) / f[0])
        bisect.insort(downs, (row["prev_close"] - row["low"]) / f[0])
        if len(ups) >= HL_MIN_DAYS:                                        # [R176] 價位機率表逐日前推驗證
            lad = _touch_ladder(row["prev_close"], f[0], {"ups": ups, "downs": downs})
            for r in (lad or {}).get("rows", []):
                touched = row["high"] >= r["level"] if r["side"] == "up" else row["low"] <= r["level"]
                touch_chk.append((r["p"], touched))
        bisect.insort(closes, (row["close"] - row["prev_close"]) / f[0])      # [R176] 收市比例（價位機率表）
        e = logged.get(row["date"])
        if e and None not in (e.get("lo"), e.get("hi")):          # 當天真正發出的預測
            rec.update(forecast=e["range"], lo=e["lo"], hi=e["hi"], live=True)
            if e.get("high_lo") is not None and e.get("band_q") == HL_BAND_Q:     # [R119] 舊紀錄（80% 範圍）改用重算的
                rec.update(high=e.get("high"), low=e.get("low"), high_lo=e["high_lo"], high_hi=e["high_hi"],
                           low_lo=e["low_lo"], low_hi=e["low_hi"])
        actual = row["range"]
        hl = "high_lo" in rec and rec.get("high") is not None
        rec.update(actual=actual, err=round(actual - rec["forecast"], 1),
                   hit_range=rec["lo"] <= actual <= rec["hi"],
                   actual_high=row["high"], actual_low=row["low"],
                   hit_high=(rec["high_lo"] <= row["high"] <= rec["high_hi"]) if hl else None,
                   hit_low=(rec["low_lo"] <= row["low"] <= rec["low_hi"]) if hl else None,
                   err_high=round(row["high"] - rec["high"], 1) if hl else None,
                   err_low=round(row["low"] - rec["low"], 1) if hl else None)
        rec["hit"] = (rec["hit_high"] and rec["hit_low"]) if hl else None     # [R109] 日：高、低都落在預計範圍才算 ✅
        for k in ("forecast", "lo", "hi", "high", "low", "high_lo", "high_hi", "low_lo", "low_hi"):
            if rec.get(k) is not None:
                rec[k] = round(rec[k], 1)
        day.append(rec)
    rng = [r["range"] for r in completed if r.get("range")]
    out = {"day": {**_acc_summary(day, ("hit_range", "hit_high", "hit_low"), HL_OK_PCT_BY["day"]), "records": day,
                   "cal": {"ups": ups, "downs": downs, "closes": closes} if len(ups) >= HL_MIN_DAYS else None,   # [R176]
                   "touch_check": _touch_check(touch_chk[-TOUCH_CHECK_DAYS * TOUCH_LEVELS * 2:]),
                   "recent_ranges": ({"r1": rng[-1], "r5": sum(rng[-5:]) / 5, "r22": sum(rng[-22:]) / 22} if len(rng) >= 22 else None)}}
    for kind in ("week", "month"):
        groups = {}
        for i, row in enumerate(completed):
            groups.setdefault(_peak_key(row["date"], kind), []).append(i)
        recs, ratios, pups, pdowns, pcloses = [], [], [], [], []
        for key, idx in groups.items():
            if key == open_keys.get(kind):
                continue
            f = har.get(idx[0])
            if not f:
                continue
            big_r = f[0] * math.sqrt(len(idx))
            p_high, p_low = max(completed[i]["high"] for i in idx), min(completed[i]["low"] for i in idx)
            actual = p_high - p_low
            ref = completed[idx[0]].get("prev_close")                  # [R120] 段首的昨收
            rec = {"key": key, "first": completed[idx[0]]["date"], "sessions": len(idx), "R": round(big_r, 1),
                   "actual": round(actual, 1), "actual_high": p_high, "actual_low": p_low, "hit": None, "hit_range": None}
            if len(ratios) >= PERIOD_CAL_MIN:
                srt = sorted(ratios)
                rec.update(forecast=round(big_r * _quantile(srt, 0.5)), lo=round(big_r * _quantile(srt, 0.1)),
                           hi=round(big_r * _quantile(srt, 0.9)))
                rec.update(err=round(actual - rec["forecast"], 1), hit_range=rec["lo"] <= actual <= rec["hi"])
                rec["hit"] = rec["hit_range"]
                if ref and len(pups) >= PERIOD_CAL_MIN:                   # [R120] 週、月的高位／低位與預計範圍（同今日卡）
                    hl = _hl_levels(ref, big_r, sorted(pups), sorted(pdowns), _hl_band_q(kind))
                    rec.update(hl, hit_high=hl["high_lo"] <= p_high <= hl["high_hi"], hit_low=hl["low_lo"] <= p_low <= hl["low_hi"],
                               err_high=round(p_high - hl["high"], 1), err_low=round(p_low - hl["low"], 1))
                    rec["hit"] = rec["hit_high"] and rec["hit_low"]
            ratios.append(actual / big_r)
            if ref:
                pups.append((p_high - ref) / big_r); pdowns.append((ref - p_low) / big_r)
                pcloses.append((completed[idx[-1]]["close"] - ref) / big_r)        # [R176]
            recs.append(rec)
        roll = _roll_calibrate(completed, har, groups, open_keys.get(kind), ROLL_BAND_Q[kind])      # [R124]
        out[kind] = {**_acc_summary(recs, ("hit_range", "hit_high", "hit_low"), HL_OK_PCT_BY[kind]), "records": recs,
                     "cal": ({"ups": sorted(pups), "downs": sorted(pdowns), "closes": sorted(pcloses)}
                             if len(pups) >= PERIOD_CAL_MIN else None),
                     "cal_roll": roll["cal"], "roll_mid": roll["mid"]}
    return out


def _roll_calibrate(completed, har, groups, open_key, q):
    """[R124] 邊走邊改的比例：每段每一天 k（已走 k 日）記 (之後的最高 − 當日收) ÷ (翌日 R̂ × √剩餘日數)、(當日收 − 之後的最低) ÷ 同一數。
    逐段前推；另在每段走到一半時用之前各段的比例評分（高、低都落在更新後的範圍）。回傳 {cal, mid}。"""
    ups, downs, mid = [], [], []
    n_periods = 0
    for key, idx in groups.items():
        if key == open_key or len(idx) < 2:
            continue
        n = len(idx)
        rows_p = [completed[i] for i in idx]
        this_ups, this_downs = [], []
        k_mid = n // 2
        for k in range(1, n):
            f = har.get(idx[k])
            if not f:
                continue
            c = rows_p[k - 1]["close"]
            r_rem = f[0] * math.sqrt(n - k)
            rem_hi = max(r["high"] for r in rows_p[k:]); rem_lo = min(r["low"] for r in rows_p[k:])
            this_ups.append((rem_hi - c) / r_rem); this_downs.append((c - rem_lo) / r_rem)
            if k == k_mid and n_periods >= PERIOD_CAL_MIN and len(ups) >= ROLL_MIN_SAMPLES:
                hs = max(r["high"] for r in rows_p[:k]); ls = min(r["low"] for r in rows_p[:k])
                lv = _roll_levels(hs, ls, c, r_rem, sorted(ups), sorted(downs), q)
                p_hi = max(r["high"] for r in rows_p); p_lo = min(r["low"] for r in rows_p)
                mid.append({"hit_high": lv["high_lo"] <= p_hi <= lv["high_hi"], "hit_low": lv["low_lo"] <= p_lo <= lv["low_hi"],
                            "width": (lv["high_hi"] - lv["high_lo"] + lv["low_hi"] - lv["low_lo"]) / 2,
                            "err_high": p_hi - lv["high"], "err_low": p_lo - lv["low"]})
        ups += this_ups; downs += this_downs
        n_periods += 1
    cal = {"ups": sorted(ups), "downs": sorted(downs)} if n_periods >= PERIOD_CAL_MIN and len(ups) >= ROLL_MIN_SAMPLES else None
    summary = None
    if mid:
        summary = {"n": len(mid), "hit_rate": round(sum(m["hit_high"] and m["hit_low"] for m in mid) / len(mid) * 100),
                   "hit_high_rate": round(sum(m["hit_high"] for m in mid) / len(mid) * 100),
                   "hit_low_rate": round(sum(m["hit_low"] for m in mid) / len(mid) * 100),
                   "width": round(sum(m["width"] for m in mid) / len(mid)),
                   "mae_high": round(sum(abs(m["err_high"]) for m in mid) / len(mid), 1),
                   "mae_low": round(sum(abs(m["err_low"]) for m in mid) / len(mid), 1)}
    return {"cal": cal, "mid": summary}


def _roll_levels(hs, ls, c, r_rem, ups_sorted, downs_sorted, q):
    """[R124] 最新預測：已出現的高／低 與 「當日收 ± 比例 × 剩餘預測」取較極端的一邊。"""
    up = lambda p: max(hs, c + _quantile(ups_sorted, p) * r_rem)
    dn = lambda p: min(ls, c - _quantile(downs_sorted, p) * r_rem)
    return {"high": round(up(0.5)), "high_lo": round(up(q)), "high_hi": round(up(1 - q)),
            "low": round(dn(0.5)), "low_lo": round(dn(1 - q)), "low_hi": round(dn(q))}


def _hl_levels(ref, big_r, ups_sorted, downs_sorted, q=None):
    """[R120] 由昨收、預測波幅與過去比例算預測高位／低位與預計範圍（分位 q，預設 HL_BAND_Q）。"""
    q = HL_BAND_Q if q is None else q
    return {"high": round(ref + _quantile(ups_sorted, 0.5) * big_r), "high_lo": round(ref + _quantile(ups_sorted, q) * big_r),
            "high_hi": round(ref + _quantile(ups_sorted, 1 - q) * big_r), "low": round(ref - _quantile(downs_sorted, 0.5) * big_r),
            "low_lo": round(ref - _quantile(downs_sorted, 1 - q) * big_r), "low_hi": round(ref - _quantile(downs_sorted, q) * big_r)}


TOUCH_LEVELS = 4                                # [R176] 價位機率表：昨收上下各幾級
TOUCH_MIN_SAMPLES = {"day": HL_MIN_DAYS, "week": 20, "month": 12}


def _nice_step(x):
    """最接近 x 的「整數級距」：1、2、2.5、5 × 10 的次方（恒指日約 100、ES 日約 10）。"""
    if not x or x <= 0:
        return None
    mag = 10 ** math.floor(math.log10(x))
    return min((m * mag for m in (1, 2, 2.5, 5, 10)), key=lambda v: abs(v - x))


TOUCH_CHECK_DAYS = 250                          # [R176] 前推驗證只看最近 250 天
TOUCH_BUCKETS = ((0, 20), (20, 50), (50, 101))


def _touch_check(pairs):
    """[R176] [(預測機率%, 實際有冇碰到)] → 每組（<20%、20–50%、≥50%）的平均預測與實際碰到比率。"""
    out = []
    for lo, hi in TOUCH_BUCKETS:
        g = [(p, t) for p, t in pairs if lo <= p < hi]
        if len(g) >= 20:
            out.append({"lo": lo, "hi": min(hi, 100), "n": len(g), "pred": round(sum(p for p, _ in g) / len(g)),
                        "actual": round(sum(1 for _, t in g if t) / len(g) * 100)})
    return out or None


def _share_ge(sorted_vals, x):
    return (len(sorted_vals) - bisect.bisect_left(sorted_vals, x)) / len(sorted_vals)


def _touch_ladder(ref, big_r, cal, hs=None, ls=None):
    """[R176] 價位機率表。ref：昨收（週、月 = 段首昨收）；big_r：該段預測波幅 R̂；cal：過去各段的
    (高−ref)÷R̂、(ref−低)÷R̂、(收−ref)÷R̂ 排序清單。上方價位 L 的觸及機率 = 過去 (高−ref)÷R̂ ≥ (L−ref)÷R̂ 的比率；
    下方同理。hs／ls：該段已出現的高／低（已觸及的價位標 100%）。收市：收高過 ref 的比率、收市八成範圍。
    只用之前已完結的日子（同預計範圍一樣逐日前推），不是期權隱含機率。"""
    ups, downs, closes = cal.get("ups") or [], cal.get("downs") or [], cal.get("closes") or []
    step = _nice_step(big_r * 0.25)
    if not (ref and big_r and step and ups and downs):
        return None
    base = math.floor(ref / step) * step
    rows = []
    for k in range(TOUCH_LEVELS, 0, -1):                          # 上方：由遠到近
        lv = base + k * step
        hit = hs is not None and hs >= lv
        rows.append({"level": lv, "side": "up", "dist": lv - ref, "hit": hit,
                     "p": 100 if hit else round(_share_ge(ups, (lv - ref) / big_r) * 100)})
    for k in range(0 if base < ref else 1, TOUCH_LEVELS + (0 if base < ref else 1)):    # 下方：由近到遠
        lv = base - k * step
        hit = ls is not None and ls <= lv
        rows.append({"level": lv, "side": "down", "dist": lv - ref, "hit": hit,
                     "p": 100 if hit else round(_share_ge(downs, (ref - lv) / big_r) * 100)})
    out = {"ref": ref, "step": step, "rows": rows, "n": len(ups)}
    if len(closes) >= 10:
        out.update(close_up=round(_share_ge(closes, 1e-12) * 100),
                   close_lo=round(ref + _quantile(closes, 0.1) * big_r), close_hi=round(ref + _quantile(closes, 0.9) * big_r),
                   close_mid=round(ref + _quantile(closes, 0.5) * big_r))
    return out


def _fy_touch_html(kind, fc, per, acc):
    """[R176] 預測卡內的價位機率表（日、週、月共用）。"""
    cal = (acc or {}).get("cal")
    if not fc or not cal:
        return ""
    ref = fc.get("ref_close")
    big_r = fc.get("range") if kind == "day" else fc.get("big_r")
    if len(cal.get("ups") or []) < TOUCH_MIN_SAMPLES[kind]:
        return ""
    hs = (per or {}).get("high", {}).get("ext") if per else None
    ls = (per or {}).get("low", {}).get("ext") if per else None
    t = _touch_ladder(ref, big_r, cal, hs, ls)
    if not t:
        return ""
    unit = {"day": "今日", "week": "本週內", "month": "本月內"}[kind]
    ref_zh = "昨收" if kind == "day" else "段首昨收"
    body = []
    for r in t["rows"]:
        if r["side"] == "down" and body and body[-1][0] == "up":
            body.append(("ref", f"<tr class='fy-ref'><td>{_n(ref)}</td><td>{ref_zh}</td><td>—</td></tr>"))
        mark = "✅ 已觸及" if r["hit"] else f"{r['p']}%"
        body.append((r["side"], f"<tr><td>{'⬆️' if r['side'] == 'up' else '⬇️'} {_n(r['level'])}</td>"
                                f"<td>{r['dist']:+,.0f}</td><td><span class='fy-pbar' style='--p:{r['p']}%'></span>{mark}</td></tr>"))
    close = ""
    if t.get("close_up") is not None:
        when = "今日收市" if kind == "day" else ("本週最後一個交易日收市" if kind == "week" else "本月最後一個交易日收市")
        close = (f"<div class='fy-band'>📍 {when}：高過{ref_zh}的機率 <b>{t['close_up']}%</b>；"
                 f"十次有八次收在 {_n(t['close_lo'])}–{_n(t['close_hi'])}（中位 {_n(t['close_mid'])}）</div>")
    chk = (acc or {}).get("touch_check") if kind == "day" else None
    if chk:
        close += ("<div class='fy-band'>🧪 過去 " + str(TOUCH_CHECK_DAYS) + " 天前推驗證（每天只用之前數據）："
                  + "；".join(f"預測 {c['lo']}–{c['hi']}%（平均 {c['pred']}%）實際碰到 <b>{c['actual']}%</b>" for c in chk)
                  + "</div>")
    return ("<details class='fy-touch' open><summary>🎲 價位機率表（" + unit + "會不會碰到）</summary>"
            "<table class='fy-ttable'><tr><th>價位</th><th>距" + ref_zh + "</th><th>" + unit + "觸及機率</th></tr>"
            + "".join(x[1] for x in body) + "</table>" + close
            + f"<div class='fy-note'>按過去 {t['n']:,} {'天' if kind == 'day' else '段'}「實際高／低離{ref_zh}幾多個預測波幅」的分佈，"
              f"換算今次預測波幅 {_n(big_r)} 點下每個價位被碰到的比率（級距 {_n(t['step'])} 點）。"
              "只係統計估計、唔係期權隱含機率；沽期權揀行使價時可以對照（例：觸及機率 10% ≈ 十次有一次會碰到）。</div></details>")


# ---- 「怎樣用來賺錢」四個方向  [R106] ---------------------------------------------
# 方向二的數字來自 research/hsi_futures_range/fade_pnl.py（MONEY_REPORT.md）；其餘三個方向未回測，只顯示今天的數字。
FUTU_IV_SYMBOL = "HK.800000"                    # 恒指週期權（本地腳本每 5 分鐘推價平附近 10 檔）
FUTU_VHSI_SYMBOL = "HK.800125"                  # [R107] 恒指波幅指數 VHSI（FUTU_SYMBOLS 加上它才有即時值）
VHSI_SELL_RATIO = 1.2                           # [R107] VHSI ÷ 預測 ≥ 1.2 才賣（回測約四週一次，research/.../vol_premium.py）
RANGE_TO_SIGMA = 1.596                          # 布朗運動：期望波幅 ≈ 1.596 × σ


FUTU_IV_TERM_MAX_AGE = 72 * 3600                 # [R178] 週末用週五最後一份；超過三日當舊


def futu_iv_term(symbol, calendar=None, now=None):
    """[R178] futu/iv_push.py 推上嚟嘅本週／下週／月尾期權（別名 HK.HSI_IV／US.ES_IV／US.NQ_IV）→ 每個到期日嘅價平 IV。
    價平 = 離標的現價最近嘅行使價，Call、Put IV 平均；days = 今日之後到到期日（包括到期日）嘅交易日數。冇數據 → None。"""
    m = futu_market(symbol)
    alias = m.get("iv_alias")
    snap = read_futu_snapshot(alias) if alias else {}
    if not isinstance(snap, dict) or snap.get("error"):
        return None
    bars = snap.get("bars") or []
    spot = to_float(bars[-1].get("close")) if bars else None
    if not spot:
        return None
    by_exp, quotes = {}, []
    for o in snap.get("options") or []:
        k, iv = to_float(o.get("strike")), to_float(o.get("iv"))
        if k and iv and o.get("expiry"):
            by_exp.setdefault(o["expiry"], []).append((k, iv))
        if k and o.get("expiry"):                                        # [R194] 逐張買賣價，操作箱計合計權利金用
            quotes.append({"expiry": o["expiry"], "type": str(o.get("option_type") or "").upper()[:1], "strike": k,
                           "bid": to_float(o.get("bid")), "ask": to_float(o.get("ask")), "iv": iv})
    now = now or datetime.now(timezone.utc)
    today = now.astimezone(m["tz"]).date()
    rows = []
    for exp in sorted(by_exp):
        pts = by_exp[exp]
        atm = min({k for k, _ in pts}, key=lambda k: abs(k - spot))
        ivs = [iv for k, iv in pts if k == atm]
        try:
            end = datetime.strptime(exp, "%Y-%m-%d").date()
        except ValueError:
            continue
        days, d = 0, today
        while d < end and days < 400:
            d += timedelta(days=1)
            if futu_trading_day(d.isoformat(), calendar or {}) if m["calendar"] else d.weekday() < 5:
                days += 1
        rows.append({"expiry": exp, "strike": atm, "iv": round(sum(ivs) / len(ivs), 2), "days": days,
                     "sigma": round(sum(ivs) / len(ivs) / 100 * math.sqrt(max(days, 1) / 252) * spot)})
    if not rows:
        return None
    age = futu_age_sec(snap, now.timestamp())
    return {"alias": alias, "spot": spot, "source": str(snap.get("source") or "").partition(":")[2], "rows": rows,
            "quotes": quotes, "age": age, "fresh": age is not None and age <= FUTU_IV_TERM_MAX_AGE, "received_utc": snap.get("received_utc")}


def futu_iv_compare(fc, now=None):
    """方向一：恒指期權價平 IV 對風揚陣預測的年化波幅。沒有期權或預測 → None。
    最新 K 線離現在超過 20 分鐘（休市、週末）→ fresh=False，報價不可信。"""
    har = None
    if fc and fc.get("range") and fc.get("ref_close"):
        har = fc["range"] / RANGE_TO_SIGMA / fc["ref_close"] * math.sqrt(252) * 100
    out = {"har_vol": round(har, 1) if har else None}
    vsnap = read_futu_snapshot(FUTU_VHSI_SYMBOL)                  # [R107] 回測用的是 VHSI，判斷以它為準
    vbars = (vsnap.get("bars") or []) if isinstance(vsnap, dict) and not vsnap.get("error") else []
    vhsi = to_float(vbars[-1].get("close")) if vbars else None
    if vhsi:
        out.update(vhsi=round(vhsi, 2), vhsi_time=str(vbars[-1].get("time_key", ""))[:16],
                   vhsi_ratio=round(vhsi / har, 2) if har else None)
    snap = read_futu_snapshot(FUTU_IV_SYMBOL)
    bars = (snap.get("bars") or []) if isinstance(snap, dict) and not snap.get("error") else []
    spot = to_float(bars[-1].get("close")) if bars else None
    opts = [o for o in (snap.get("options") or [] if bars else []) if to_float(o.get("iv")) and to_float(o.get("strike"))]
    if spot and opts:
        strike = min({o["strike"] for o in opts}, key=lambda k: abs(k - spot))
        ivs = [o["iv"] for o in opts if o["strike"] == strike]
        iv = sum(ivs) / len(ivs)
        now_hk = (now or datetime.now(timezone.utc)).astimezone(HK_TZ).replace(tzinfo=None)
        try:
            lag = (now_hk - datetime.strptime(str(bars[-1]["time_key"])[:16], "%Y-%m-%d %H:%M")).total_seconds()
        except ValueError:
            lag = None
        out.update(iv=round(iv, 1), strike=strike, expiry=opts[0].get("expiry"), spot=spot,
                   ratio=round(iv / har, 2) if har else None, fresh=lag is not None and -600 <= lag <= 1200)
    return out if ("iv" in out or "vhsi" in out) else None


# ---- 📒 紙上交易：三條策略跟實時 5 分 K 走，逐筆記錄  [R116] -------------------------------
# 回測挑出來的三條（規格與回測見 research/hsi_futures_range/PAPER_TRADING.md）：
#   SNAKE   🐍 蛇蟠陣本身：前 3 個蛇日（日市屬當天、夜市屬翌日）的最高／最低做通道，觸價反手、永遠在場；
#           止損單成交（開市已越過用開市價），每個蛇日每個方向最多一次。
#   B_S_R3  🅱️ 機率法「高位已出現」「低位已出現」都亮後的下一根開市入，方向跟蛇當時持倉，止蝕 = 九成日範圍邊
#           （固定），3R 止賺，蛇反手就平倉，可持倉多日；一天最多一筆。
#   A_S_R2  🅰️ 耗盡回落同上，2R 止賺。
# 每包即月期貨 5 分 K 到達時處理新 K 線；狀態、逐筆紀錄與待發通知存 futu/paper/<代號>.json，
# 通知跟高低位通知一起由 ?view=futu_range&report=signals 給排程發 Telegram。
# 第一次啟動用之前 PAPER_BOOT_DAYS 個交易日的 K 線（5 分 K 不夠就用 15 分 K 封存）把蛇的持倉算出來，那段不記交易、不發通知。
# 只是紙上紀錄，不接任何下單。
PAPER_DIR = "futu/paper"
PAPER_VERSION = 1
PAPER_COST = 3.0                                 # 每筆來回成本（點），跟回測相同
PAPER_SNAKE_N = 3                                # 蛇蟠陣：前 3 個蛇日通道
PAPER_BOOT_DAYS = 12                             # 第一次啟動回看的交易日數
PAPER_BOOT_MIN_BARS = 20                         # 一個交易日的 5 分 K 少於這個數就改用 15 分 K 封存
PAPER_KEEP = 2000
PAPER_NOTICE_KEEP = 300
PAPER_STRATS = {                                 # 名稱 → 顯示名、用哪個訊號、止賺倍數（None = 蛇本身）
    "SNAKE": {"zh": "🐍 蛇蟠陣", "signal": None, "rr": None, "css": "",
              "desc": "前 3 個蛇日的最高／最低做通道，觸價反手、永遠在場（回測 36 年有效，近年優勢變小）"},
    "B_S_R3": {"zh": "🅱️＋跟蛇＋3R", "signal": "B", "rr": 3.0, "css": "week",
               "desc": "機率法「高位已現」「低位已現」都亮後下一根開市入，方向跟蛇，止蝕九成日範圍邊，3R 止賺，蛇反手就平"},
    "A_S_R2": {"zh": "🅰️＋跟蛇＋2R", "signal": "A", "rr": 2.0, "css": "month",
               "desc": "耗盡回落兩邊都亮後同樣規則入市，2R 止賺"},
}
PAPER_TAG = f"📒{FENGYANG_TAG}紙上交易"
PAPER_SIDE_ZH = {1: "做多", -1: "做空", 0: "空手"}
PAPER_GATE_TH = 1.2                              # [R118] 開閘門檻：今日 R̂ ÷ 過去 250 日 R̂ 中位 ≥ 1.2（vol_gate.py）
PAPER_GATE_LOOKBACK = 250
PAPER_GATE_MIN_DAYS = 60                         # 歷史預測少於這麼多天就沒有開閘指標（一律 1 張）
PAPER_GATE_LOTS = 2                              # 開閘日入市的張數（其餘 1 張）
PAPER_LEVEL_KEYS = ("high_edge95", "low_edge95", "high", "low", "range", "ref_close", "rhat_med250", "gate_ratio", "gate_open")


def _paper_lots(lv):
    """[R118] 今日入市張數與開閘比值：開閘 → 2 張，否則（含沒有指標）1 張。"""
    lv = lv or {}
    return (PAPER_GATE_LOTS if lv.get("gate_open") else 1), lv.get("gate_ratio")


def _paper_gate_text(lv):
    lv = lv or {}
    r = lv.get("gate_ratio")
    if r is None:
        return "開閘指標未有（歷史預測不足）→ 1 張"
    if lv.get("gate_open"):
        return f"⚡ 今日開閘（R̂ ÷ {PAPER_GATE_LOOKBACK} 日中位 {r:.2f} ≥ {PAPER_GATE_TH:g}）→ {PAPER_GATE_LOTS} 張"
    return f"🚪 今日未開閘（R̂ ÷ {PAPER_GATE_LOOKBACK} 日中位 {r:.2f} < {PAPER_GATE_TH:g}）→ 1 張"


def futu_paper_file(symbol):
    return f"{PAPER_DIR}/{ARCHIVE_SAFE_RE.sub('_', symbol)}.json"


def _paper_new_state(symbol):
    return {"version": PAPER_VERSION, "symbol": symbol, "started_utc": fmt_utc(), "last_bar": None, "last_session": None,
            "snake": {"pos": 0, "px": None, "entry_time": None, "cur": None, "hist": [], "used": [],
                      "phase": None, "session": None, "upper": None, "lower": None, "boot": False},
            "open": {}, "trades": [], "notices": [], "day": {"date": None, "levels": None, "done": []}}


def _paper_phase(bar, session, symbol=None):
    """蛇日的兩段：日市（09:00–16:59，屬當天）、夜市（屬下一個蛇日）。[R130] 不分日夜的市場（US 整段一天）全部算 day。"""
    if not futu_market(symbol)["snake_split"]:
        return "day"
    t = bar["time_key"]
    return "day" if t[:10] == session and "09:00" <= t[11:16] < "17:00" else "night"


def _paper_hhmm(time_key):
    return f"{time_key[5:10]} {time_key[11:16]}"


def _paper_trade(strat, side, entry_time, entry_px, exit_time, exit_px, why, cost, stop=None, target=None, boot=False,
                 lots=1, gate=None):
    gross = (exit_px - entry_px) * side
    risk = abs(entry_px - stop) if stop is not None else None
    return {"strat": strat, "side": side, "entry_time": entry_time, "entry_price": entry_px, "stop": stop, "target": target,
            "exit_time": exit_time, "exit_price": exit_px, "exit_reason": why, "gross": round(gross, 1), "cost": cost,
            "net": round(gross - cost, 1), "risk": risk,
            "r_multiple": round((gross - cost) / risk, 3) if risk else None, "boot": boot,
            "lots": lots, "gate": gate}                                  # [R118] 入市日張數（開閘 2、否則 1）與 R̂ 比值


def _paper_dd(xs):
    eq = peak = dd = 0.0
    for x in xs:
        eq += x
        peak = max(peak, eq)
        dd = max(dd, peak - eq)
    return dd


def _paper_stats(trades):
    nets = [t["net"] for t in trades]
    if not nets:
        return {"n": 0}
    wins, losses = [x for x in nets if x > 0], [x for x in nets if x <= 0]
    aw = sum(wins) / len(wins) if wins else None
    al = sum(losses) / len(losses) if losses else None
    rs = [t["r_multiple"] for t in trades if t.get("r_multiple") is not None]
    lots = [t.get("lots") or 1 for t in trades]                         # [R118] 開閘雙倍那條帳：淨點數 × 入市日張數
    tilt = [x * k for x, k in zip(nets, lots)]
    gate = [x for x, k in zip(nets, lots) if k > 1]
    return {"n": len(nets), "win": len(wins) / len(nets), "avg_win": aw, "avg_loss": al,
            "rrr": (aw / -al) if aw and al else None, "mean": sum(nets) / len(nets), "total": sum(nets), "dd": _paper_dd(nets),
            "R": sum(rs) / len(rs) if rs else None,
            "total_tilt": sum(tilt), "dd_tilt": _paper_dd(tilt), "gate_n": len(gate), "gate_total": sum(gate),
            "rest_total": sum(nets) - sum(gate)}


def _paper_snake_step(st, b, session, cost, live, lv=None):
    """一根 K 線：日市收完就換蛇日，再按通道觸價反手。回傳這根的反手 [(新持倉, 成交價, 被平掉那筆的紀錄或 None)]。
    lv：這個交易日的九成邊與開閘指標（新持倉的張數照它記）。"""
    sn = st["snake"]
    phase = _paper_phase(b, session, st.get("symbol"))
    if sn["phase"] == "day" and (phase == "night" or session != sn["session"]):
        if sn["cur"]:
            sn["hist"] = (sn["hist"] + [sn["cur"]])[-PAPER_SNAKE_N:]
        sn["cur"], sn["used"] = None, []
        if len(sn["hist"]) >= PAPER_SNAKE_N:
            sn["upper"], sn["lower"] = max(h for h, _ in sn["hist"]), min(l for _, l in sn["hist"])
    sn["phase"], sn["session"] = phase, session
    flips = []
    if sn["upper"] is not None:
        for side in (("down", "up") if sn["pos"] > 0 else ("up", "down")):
            if side == "up" and sn["pos"] <= 0 and "up" not in sn["used"] and b["high"] >= sn["upper"]:
                fill, new = max(sn["upper"], b["open"]), 1
            elif side == "down" and sn["pos"] >= 0 and "down" not in sn["used"] and b["low"] <= sn["lower"]:
                fill, new = min(sn["lower"], b["open"]), -1
            else:
                continue
            closed = None
            if sn["pos"] and live:
                closed = _paper_trade("SNAKE", sn["pos"], sn["entry_time"], sn["px"], b["time_key"], fill, "蛇反手", cost,
                                      boot=sn.get("boot", False), lots=sn.get("lots") or 1, gate=sn.get("gate"))
            lots, gate = _paper_lots(lv)
            sn.update(pos=new, px=fill, entry_time=b["time_key"], boot=not live, lots=lots, gate=gate)
            sn["used"].append(side)
            flips.append((new, fill, closed))
    sn["cur"] = [b["high"], b["low"]] if not sn["cur"] else [max(sn["cur"][0], b["high"]), min(sn["cur"][1], b["low"])]
    return flips


def _paper_exit(tr, b, flips):
    """持倉管理（與 hl_signal.simulate 相同）：回傳 (出場價, 原因) 或 None。"""
    s, stop, tg, rr = tr["side"], tr["stop"], tr["target"], tr["rr"]
    if (b["open"] - stop) * s <= 0:
        return b["open"], "止蝕（跳空）"
    if tg is not None and (b["open"] - tg) * s >= 0:
        return b["open"], f"{rr:g}R 止賺"
    hit = (b["low"] <= stop) if s > 0 else (b["high"] >= stop)
    against = [f for f in flips if f[0] == -s]
    if hit or against:
        c = ([(stop, "止蝕")] if hit else []) + ([(against[0][1], "蛇反手")] if against else [])
        return min(c, key=lambda x: x[0] * s)
    if tg is not None and ((b["high"] >= tg) if s > 0 else (b["low"] <= tg)):
        return tg, f"{rr:g}R 止賺"
    return None


def _paper_trigger(signals, session):
    """今天每個訊號兩邊都亮了嗎？→ {訊號: 後亮那邊的 K 線時間}。"""
    out = {}
    for strat, cfg in PAPER_STRATS.items():
        k = cfg["signal"]
        if not k:
            continue
        hi = signals.get(f"day:{session}:high:{k}")
        lo = signals.get(f"day:{session}:low:{k}")
        if hi and lo and hi.get("asof") and lo.get("asof"):
            out[strat] = max(str(hi["asof"]), str(lo["asof"]))
    return out


def _paper_notice(st, kind, strat, time_key, text):
    st["notices"] = (st["notices"] + [{"id": f"paper:{strat}:{kind}:{time_key}", "strat": strat, "kind": kind,
                                       "made_utc": fmt_utc(), "sent": False, "text": text}])[-PAPER_NOTICE_KEEP:]


def _paper_totals(st, strat):
    s = _paper_stats([t for t in st["trades"] if t["strat"] == strat])
    return (f"策略累計 {s['n']} 筆 {s['total']:+,.0f} 點（開閘雙倍 {s['total_tilt']:+,.0f}）" if s["n"] else "策略第一筆")


def _paper_run(st, sessions, bars_by, levels_by, trig_by, boot, cost):
    """純函數：把新 K 線跑過三條策略，直接改 st。boot 裡的交易日是啟動期（只算蛇的持倉，不記交易、不發通知）。"""
    zh = {k: v["zh"] for k, v in PAPER_STRATS.items()}
    for session in sessions:
        live = session not in boot
        if st["day"].get("date") != session:
            st["day"] = {"date": session, "levels": levels_by.get(session), "done": []}
        elif levels_by.get(session) and (not st["day"].get("levels") or "gate_ratio" not in st["day"]["levels"]):
            st["day"]["levels"] = levels_by[session]                  # 沒算到、或 R118 前的舊紀錄沒有開閘指標 → 補上
        lv, trig = st["day"].get("levels") or {}, trig_by.get(session, {})
        for b in bars_by.get(session, []):
            t = b["time_key"]
            if st["last_bar"] and t <= st["last_bar"]:
                continue
            prev = st["last_bar"] if st["last_session"] == session else None
            pos_before = st["snake"]["pos"]
            flips = _paper_snake_step(st, b, session, cost, live, lv)
            if live:
                for new, fill, closed in flips:
                    if closed:
                        st["trades"] = (st["trades"] + [closed])[-PAPER_KEEP:]
                    txt = (f"{PAPER_TAG} {zh['SNAKE']}：{'反手' if closed else ''}{PAPER_SIDE_ZH[new]} {fill:,.0f}（{_paper_hhmm(t)}）"
                           f"×{st['snake']['lots']} 張\n"
                           f"通道 {st['snake']['upper']:,.0f}／{st['snake']['lower']:,.0f}"
                           + (f"；上一筆 {closed['net']:+,.0f} 點" + (f"（×{closed['lots']} 張 = {closed['net'] * closed['lots']:+,.0f}）"
                                                                    if (closed.get("lots") or 1) > 1 else "")
                              + f"，{_paper_totals(st, 'SNAKE')}" if closed else "")
                           + f"\n{_paper_gate_text(lv)}\n紙上紀錄，不是真實下單。")
                    _paper_notice(st, "flip", "SNAKE", t, txt)
            for strat, cfg in PAPER_STRATS.items():
                if not cfg["signal"]:
                    continue
                tr = st["open"].get(strat)
                later = trig.get(strat)
                if (not tr and live and later and strat not in st["day"]["done"] and t > later and (prev is None or prev <= later)
                        and pos_before and lv.get("high_edge95") is not None):
                    st["day"]["done"].append(strat)
                    side, px = pos_before, b["open"]
                    stop = lv["low_edge95"] if side > 0 else lv["high_edge95"]
                    if (stop - px) * side < 0:
                        risk = abs(px - stop)
                        lots, gate = _paper_lots(lv)
                        tr = {"side": side, "entry_time": t, "entry_price": px, "stop": stop, "risk": risk, "rr": cfg["rr"],
                              "target": px + side * cfg["rr"] * risk, "session": session, "snake_at_entry": pos_before,
                              "lots": lots, "gate": gate}
                        st["open"][strat] = tr
                        _paper_notice(st, "entry", strat, t,
                                      f"{PAPER_TAG} {zh[strat]}：{PAPER_SIDE_ZH[side]} {px:,.0f}（{_paper_hhmm(t)}）×{lots} 張\n"
                                      f"止蝕 {stop:,.0f}（九成日範圍邊）・目標 {tr['target']:,.0f}（{cfg['rr']:g}R）・風險 {risk:,.0f} 點\n"
                                      f"兩邊「{'機率法' if cfg['signal'] == 'B' else '耗盡回落'}」訊號都已亮；蛇蟠陣目前{PAPER_SIDE_ZH[side]}。\n"
                                      f"{_paper_gate_text(lv)}\n紙上紀錄，不是真實下單。")
                if tr:
                    done = _paper_exit(tr, b, flips)
                    if done:
                        px, why = done
                        rec = _paper_trade(strat, tr["side"], tr["entry_time"], tr["entry_price"], t, px, why, cost,
                                           tr["stop"], tr["target"], lots=tr.get("lots") or 1, gate=tr.get("gate"))
                        st["trades"] = (st["trades"] + [rec])[-PAPER_KEEP:]
                        st["open"].pop(strat, None)
                        if strat not in st["day"]["done"]:
                            st["day"]["done"].append(strat)
                        _paper_notice(st, "exit", strat, t,
                                      f"{PAPER_TAG} {zh[strat]}：平倉 {px:,.0f}（{_paper_hhmm(t)}）{why}\n"
                                      f"{PAPER_SIDE_ZH[tr['side']]} {tr['entry_price']:,.0f} → {px:,.0f}：{rec['net']:+,.0f} 點"
                                      f"（{rec['r_multiple']:+.2f}R）"
                                      + (f"×{rec['lots']} 張 = {rec['net'] * rec['lots']:+,.0f} 點" if rec["lots"] > 1 else "")
                                      + f"；{_paper_totals(st, strat)}。")
            st["last_bar"], st["last_session"] = t, session
    return st


def _paper_levels(symbol, session, rows_fn):
    """那天的九成日範圍邊與開閘指標：開市前紀錄有就用紀錄，沒有就即時算（R116 起才記 edge95、R118 起才記 gate_*）。"""
    fc = futu_logged_forecast(symbol, session)
    if not fc or fc.get("high_edge95") is None or "gate_ratio" not in fc:
        fc = futu_day_forecast([r for r in rows_fn() if r["date"] < session], session, symbol) or {}
    if fc.get("high_edge95") is None:
        return None
    return {k: fc.get(k) for k in PAPER_LEVEL_KEYS}


def _paper_session_bars(symbol, session, boot):
    bars = futu_session_5m(symbol, session)
    if boot and len(bars) < PAPER_BOOT_MIN_BARS:                 # 5 分 K 封存不夠（剛開始推送）→ 15 分 K
        alt = {}
        for d in _session_archive_days(session):                    # [R130]
            for b in gcs_read_json(archive_blob_name("futu_k_15m", symbol, d), []):
                if isinstance(b, dict) and b.get("time_key") and to_float(b.get("volume")) and futu_session_of(b["time_key"], symbol) == session:
                    alt[b["time_key"]] = b
        if len(alt) > len(bars):
            bars = [alt[k] for k in sorted(alt)]
    return bars


def futu_paper_update(symbol, now=None):
    """每包 5 分 K 到達時：把新 K 線跑過三條策略，狀態寫回 futu/paper/<代號>.json。回傳警告清單。"""
    try:
        today = futu_session_today(now, symbol)
        prev = gcs_read_json(futu_paper_file(symbol), {})
        fresh = not (isinstance(prev, dict) and prev.get("version") == PAPER_VERSION)
        rows = []

        def rows_fn():
            if not rows:
                rows.extend(futu_series_rows(symbol))
            return rows
        if fresh or prev.get("last_session") != today:
            dates = sorted({r["date"] for r in rows_fn()} | {today})
            if fresh:
                sessions = dates[max(0, dates.index(today) - PAPER_BOOT_DAYS):]
            else:
                last = prev.get("last_session") or today
                sessions = [d for d in dates if last <= d <= today]
        else:
            sessions = [today]
        boot = {s for s in sessions if fresh and s < today}
        bars_by = {s: _paper_session_bars(symbol, s, s in boot) for s in sessions}
        if not any(bars_by.values()):
            return []
        day = prev.get("day") or {}
        levels_by = {}
        if day.get("date") == today and day.get("levels") and "gate_ratio" in day["levels"]:
            levels_by[today] = day["levels"]
        else:
            lv = _paper_levels(symbol, today, rows_fn)
            if lv:
                levels_by[today] = lv
        sig = gcs_read_json(futu_signal_file(symbol), [])
        signals = {e.get("id"): e for e in (sig if isinstance(sig, list) else []) if isinstance(e, dict)}
        trig_by = {today: _paper_trigger(signals, today)}

        def mutate(existing):
            st = existing if (isinstance(existing, dict) and existing.get("version") == PAPER_VERSION) else _paper_new_state(symbol)
            before = len(st["notices"]), len(st["trades"]), st["last_bar"]
            _paper_run(st, sessions, bars_by, levels_by, trig_by, boot, PAPER_COST)
            if (len(st["notices"]), len(st["trades"]), st["last_bar"]) == before:
                return None, 0
            return st, len(st["notices"]) - before[0]

        added = gcs_update(futu_paper_file(symbol), mutate, default_factory=dict)
        if added:
            log_event(f"📒 [紙上交易] {symbol} 新通知 {added} 則", component="futu", symbol=symbol)
        return []
    except StorageError as exc:
        log_event(f"⚠️ [紙上交易更新失敗] {exc}", severity="WARNING", component="futu")
        return ["紙上交易更新失敗（下一包會再算）"]


def futu_paper_state(symbol):
    st = gcs_read_json(futu_paper_file(symbol), {})
    return st if isinstance(st, dict) and st.get("version") == PAPER_VERSION else None


def futu_paper_report(symbol):
    st = futu_paper_state(symbol)
    if not st:
        return {"status": "empty", "symbol": symbol, "message": "紙上交易還沒開始（等第一包 5 分 K）"}
    stats = {k: _paper_stats([t for t in st["trades"] if t["strat"] == k]) for k in PAPER_STRATS}
    lv = (st.get("day") or {}).get("levels") or {}
    return {"status": "ok", "symbol": symbol, "started_utc": st["started_utc"], "last_bar": st["last_bar"],
            "snake": st["snake"], "open": st["open"], "stats": stats, "trades": st["trades"][-200:],
            "pending_notices": sum(1 for e in st["notices"] if not e.get("sent")), "cost": PAPER_COST,
            "gate": {"date": (st.get("day") or {}).get("date"), "threshold": PAPER_GATE_TH, "lookback": PAPER_GATE_LOOKBACK,
                     "lots_open": PAPER_GATE_LOTS, "text": _paper_gate_text(lv),
                     **{k: lv.get(k) for k in ("rhat_med250", "gate_ratio", "gate_open", "range")}}}   # [R118]


def futu_paper_lines(symbol, price=None, st=None):
    """四次報告用：三條策略的持倉與累計。"""
    try:
        st = st if st is not None else futu_paper_state(symbol)
    except StorageError:
        return []
    if not st:
        return []
    parts = []
    sn = st["snake"]
    for strat, cfg in PAPER_STRATS.items():
        if strat == "SNAKE":
            pos, px, since, lots = sn["pos"], sn["px"], sn["entry_time"], sn.get("lots") or 1
        else:
            tr = st["open"].get(strat) or {}
            pos, px, since, lots = tr.get("side", 0), tr.get("entry_price"), tr.get("entry_time"), tr.get("lots") or 1
        s = _paper_stats([t for t in st["trades"] if t["strat"] == strat])
        acc = f"累計 {s['n']} 筆 {s['total']:+,.0f}（開閘雙倍 {s['total_tilt']:+,.0f}）" if s["n"] else "未有完成交易"
        if pos and px is not None:
            flo = f"，浮動 {(price - px) * pos:+,.0f}" if price else ""
            parts.append(f"{cfg['zh']} {PAPER_SIDE_ZH[pos]} {px:,.0f}×{lots} 張（{_paper_hhmm(since)} 起{flo}）；{acc}")
        else:
            parts.append(f"{cfg['zh']} 空手；{acc}")
    return [f"📒 紙上交易（不下單）{_paper_gate_text((st.get('day') or {}).get('levels'))}：" + "｜".join(parts)]


def futu_range_data(symbol):
    symbol = _futu_text(symbol, 32).upper() or FUTU_RANGE_DEFAULT
    bars = gcs_read_json(futu_daily_file(symbol), [])
    bars = sorted((b for b in bars if isinstance(b, dict)), key=lambda b: str(b.get("time_key", "")))
    today = futu_session_today(symbol=symbol)
    market = futu_market(symbol)
    calendar = gcs_read_json(FUTU_CALENDAR_FILE, {}) if market["calendar"] else {}
    after_close = False                                              # [R128] 收市後、下一個交易日未開 → 以下一個交易日為「今日」
    if futu_session_end_passed(today, None, symbol) and any(str(b.get("time_key", ""))[:10] == today for b in bars):
        nxt = datetime.strptime(today, "%Y-%m-%d")
        for _ in range(10):
            nxt += timedelta(days=1)
            if futu_trading_day(nxt.strftime("%Y-%m-%d"), calendar):
                break
        today, after_close = nxt.strftime("%Y-%m-%d"), True
    in_session = (not after_close and futu_trading_day(today, calendar) and not futu_session_end_passed(today, None, symbol)
                  and not any(str(b.get("time_key", ""))[:10] == today for b in bars))     # [R129] 今天在進行中但還沒有 K
    data = futu_range_stats(bars, today, symbol)
    snap = read_futu_snapshot(symbol)
    snap_bars = (snap.get("bars") or []) if isinstance(snap, dict) and not snap.get("error") else []
    traded = [b for b in snap_bars if to_float(b.get("volume"))]       # 略過開市前成交量 0 的佔位 K 線
    five = (traded or snap_bars or [{}])[-1]
    age = futu_age_sec(snap) if snap and not snap.get("error") else None
    log = gcs_read_json(futu_forecast_file(symbol), [])
    done_rows = data["rows"][:-1] if data["partial"] else data["rows"]
    data["live_track"] = futu_forecast_track(log if isinstance(log, list) else [], done_rows)
    logged = next((e for e in reversed(log if isinstance(log, list) else [])
                   if isinstance(e, dict) and e.get("date") == today), None)
    if logged:                                                   # 當天已記錄的預測優先（不會因為事後補數據而變）
        data["forecast"] = {**logged, "logged": True}
    elif data.get("forecast"):                                   # [R99] 未記錄：即時算，含高位／低位
        all_rows = futu_range_rows(bars)
        completed = [r for r in all_rows if r["date"] < today] if data["partial"] else all_rows
        full = futu_day_forecast(completed, today if (after_close or in_session) else data["forecast"]["date"], symbol)   # [R128][R129]
        if full:
            data["forecast"] = full
    data["peak"] = futu_peak_status(symbol)                       # [R101][R103] 算一次，頁面與文字共用
    periods = (data["peak"] or {}).get("periods") or {}
    if after_close and "day" in periods:                            # [R128] 已收市的那天不再當「今日」卡
        periods = {k: v for k, v in periods.items() if k != "day"}
        data["peak"] = {**data["peak"], "periods": periods}
    open_keys = {k: _peak_key(today, k) for k in PEAK_KINDS}       # [R104] 還沒結束的那段不計分
    open_keys.update({k: (None if p["over"] else p["key"]) for k, p in periods.items()})
    data["accuracy"] = futu_accuracy(data.pop("_completed"), data.pop("_har"),
                                     log if isinstance(log, list) else [], open_keys)
    for kind in ("week", "month"):                                   # [R120] 本週／本月的預測高位／低位（同今日卡）
        per, cal = periods.get(kind), (data["accuracy"].get(kind) or {}).get("cal")
        if not per or not per.get("forecast") or not cal:
            continue
        ref = next((r.get("prev_close") for r in done_rows if r["date"] == per["first"]), None)
        if ref is None and per["first"] == today and done_rows:
            ref = done_rows[-1]["close"]
        if ref:
            per["forecast"].update(_hl_levels(ref, per["R"], cal["ups"], cal["downs"], _hl_band_q(kind)), band_q=_hl_band_q(kind),
                                   ref_close=ref, big_r=per["R"])                  # [R176] 價位機率表用
        roll = (data["accuracy"].get(kind) or {}).get("cal_roll")                       # [R124] 最新預測（邊走邊改）
        if roll and per.get("rem") is not None and per.get("high") and per.get("low"):
            hs, ls, price = per["high"]["ext"], per["low"]["ext"], per["price"]
            if per["rem"] <= 0:
                per["forecast"]["roll"] = {"high": hs, "high_lo": hs, "high_hi": hs, "low": ls, "low_lo": ls, "low_hi": ls, "done": True}
            else:
                r_rem = per["r_today"] * math.sqrt(per["rem"])
                per["forecast"]["roll"] = {**_roll_levels(hs, ls, price, r_rem, roll["ups"], roll["downs"], ROLL_BAND_Q[kind]),
                                           "done": False, "r_rem": round(r_rem)}
            per["forecast"]["roll_mid"] = (data["accuracy"].get(kind) or {}).get("roll_mid")
    sig = gcs_read_json(futu_signal_file(symbol), [])
    data["signals"] = {e.get("id"): e for e in (sig if isinstance(sig, list) else []) if isinstance(e, dict)}
    data["peak_lines"] = futu_peak_lines(symbol, status=data["peak"], signals=sig)
    data["paper"] = futu_paper_state(symbol)                          # [R116] 紙上交易
    review_day = data["rows"][-1]["date"] if data["rows"] else None
    reviews = gcs_read_json(futu_review_file(symbol), [])
    data["reviews"] = [e for e in (reviews if isinstance(reviews, list) else [])
                       if isinstance(e, dict) and e.get("date") == review_day]
    nxt = datetime.strptime(today, "%Y-%m-%d")                       # [R105] 卡片標題的日期：下一個交易日
    while not data["partial"] and not after_close and not in_session:   # [R128][R129] today 已是要顯示的交易日
        nxt += timedelta(days=1)
        if futu_trading_day(nxt.strftime("%Y-%m-%d"), calendar) or nxt.year > 2100:
            break
    data["iv_compare"] = futu_iv_compare(data.get("forecast"))     # [R106] 方向一：期權 IV 對預測波幅
    data["iv_term"] = futu_iv_term(symbol, calendar)                 # [R178] 本週／下週／月尾價平 IV
    data.update({"symbol": symbol, "today_hk": today, "next_day": nxt.strftime("%Y-%m-%d"), "after_close": after_close,
                 "calendar": calendar,                                        # [R135] 給操作箱算操作日與到期日
                 "contract": str(snap.get("source") or "").partition(":")[2] if snap else "",
                 "snap_source": str(snap.get("source") or "") if snap else "",          # [R230] 5 分 K 來源（mt5_cfd → 頁頂警告）
                 "latest_5m": five or None,
                 "latest_5m_age_sec": None if age is None else int(age)})
    return data


# =============================================================================
# ⛰️ 地載陣：恒指即月期貨 1 分 K「升跌 ≥ 2% 逆市＋加倍攤平＋留倉」兩組前向測試  [R138]
# =============================================================================
# 規則與回測：research/hsi_futures_range/dizai_martingale.py（simulate_mg）、dizai_filters.py、RSI_AVG_DOWN_REPORT.md。
# 兩組參數都是用八年數據挑出來的（curve fitting），前向測試用來看實際跟回測差多遠。
# 逐根推進：每包 1 分 K（本地腳本 v14 每 5 分鐘推一次）到達時，只處理比上次新、而且不是最新一根（可能未收完）的 K 線；
# RSI（Wilder）與持倉狀態存在 dizai/forward/<代號>.json。上日收市、ATR20、過去 5 日升跌由交易日 K（futu/daily）計算。
DIZAI_VERSION = 2
DIZAI_SYMBOL = "HK.HSI_FRONT"
DIZAI_POINT_HKD = 50
DIZAI_COST = 1.0                                      # 每張每邊（佣金、徵費、滑點）
DIZAI_RSI_N = 14
DIZAI_CATCHUP_DAYS = 10                               # 斷了幾天以內的 1 分 K 會補算
DIZAI_TRADES_KEEP = 2000
DIZAI_VARIANTS = {
    "steady": {"name": "地載・穩", "trig": "confirm", "move": 0.02, "g_atr": 0.75, "tp": 30.0, "sl": 1000.0,
               "add_lots": (1, 2), "run5": None},
    "bold": {"name": "地載・進", "trig": "cross", "move": 0.02, "g_atr": 1.0, "tp": 150.0, "sl": 3000.0,
             "add_lots": (1, 2), "run5": 0.03},
    # [R140] 跨市場篩選：Nasdaq 同一段時間（恒指上一個交易日最後一根 → 訊號那根收市）有同方向走就不逆市
    "steady_nq": {"name": "地載・穩＋Nasdaq", "trig": "confirm", "move": 0.02, "g_atr": 0.75, "tp": 30.0, "sl": 1000.0,
                  "add_lots": (1, 2), "run5": None, "nq": True},
    "bold_nq": {"name": "地載・進＋Nasdaq", "trig": "cross", "move": 0.02, "g_atr": 1.0, "tp": 150.0, "sl": 1500.0,
                "add_lots": (1, 2), "run5": 0.03, "nq": True},
    # [R145] 地載・穩用 60 分 RSI（每小時 xx:59 那根 1 分 K 收市計 RSI(14)，轉向才入場；地載・合的成份）
    "steady60": {"name": "地載・穩60", "trig": "confirm", "move": 0.02, "g_atr": 0.75, "tp": 30.0, "sl": 1000.0,
                 "add_lots": (1, 2), "run5": None, "tf": 60},
}
DIZAI_NQ_SYMBOL = "US.NQ_FRONT"                       # [R140] MT5 推送的 NAS100 差價合約 5 分 K（紐約時間、收市時間）
DIZAI_BACKTEST = {                                    # 八年主連 1 分 K（2018-10-04 至 2026-10-09），每張每邊扣 1 點
    "steady": {"n": 298, "win": 1.0, "avg_win": 33.3, "n_sl": 0, "worst_rrr": 0.0083, "exp_train": 34.1, "exp_test": 31.6,
               "total": 9920, "max_mae": 979, "max_days": 7, "full_adds": 9,
               "sharpe": 0.58, "sharpe_train": 0.68, "sharpe_test": 0.43, "mdd_hkd": -153038, "ann_hkd": 61623,
               "by_year": {"2018": 196, "2019": 700, "2020": 1664, "2021": 774, "2022": 2330, "2023": 1317,
                           "2024": 1379, "2025": 1084, "2026": 476}},
    "bold": {"n": 192, "win": 1.0, "avg_win": 225.9, "n_sl": 0, "worst_rrr": 0.0188, "exp_train": 230.0, "exp_test": 213.1,
             "total": 43380, "max_mae": 2694, "max_days": 70, "full_adds": 22,
             "sharpe": 0.78, "sharpe_train": 0.84, "sharpe_test": 0.68, "mdd_hkd": -525388, "ann_hkd": 269475,
             "by_year": {"2018": 842, "2019": 2850, "2020": 6311, "2021": 3158, "2022": 10096, "2023": 7104,
                         "2024": 5541, "2025": 4171, "2026": 3285}},
    # [R140] research/hsi_futures_range/dizai_cross.py（Dukascopy Nasdaq 15 分 K）
    "steady_nq": {"n": 73, "win": 1.0, "avg_win": 29.5, "n_sl": 0, "worst_rrr": 0.0074, "exp_train": 30.1, "exp_test": 28.8,
                  "total": 2156, "max_mae": 564, "max_days": 4, "full_adds": 1,
                  "sharpe": 0.43, "sharpe_train": 0.30, "sharpe_test": 2.11, "mdd_hkd": -72175, "ann_hkd": 13393,
                  "by_year": {"2019": 84, "2020": 140, "2021": 112, "2022": 560, "2023": 308, "2024": 616, "2025": 224, "2026": 112}},
    "steady60": {"n": 61, "win": 1.0, "avg_win": 33.2, "n_sl": 0, "worst_rrr": 0.0083, "exp_train": 34.4, "exp_test": 30.1,
                 "total": 2024, "max_mae": 544, "max_days": 2, "full_adds": 0,
                 "sharpe": 0.91, "sharpe_train": 0.85, "sharpe_test": 2.32, "mdd_hkd": -13700, "ann_hkd": 12573,
                 "by_year": {"2018": 118, "2019": 252, "2020": 392, "2021": 302, "2022": 336, "2023": 112, "2024": 239, "2025": 189, "2026": 84}},
    "bold_nq": {"n": 54, "win": 1.0, "avg_win": 197.3, "n_sl": 0, "worst_rrr": 0.0329, "exp_train": 191.0, "exp_test": 205.9,
                "total": 10656, "max_mae": 986, "max_days": 12, "full_adds": 2,
                "sharpe": 0.99, "sharpe_train": 0.79, "sharpe_test": 1.46, "mdd_hkd": -90350, "ann_hkd": 66195,
                "by_year": {"2019": 592, "2020": 444, "2021": 592, "2022": 2516, "2023": 1776, "2024": 3256, "2025": 888, "2026": 592}},
}


# [R139] 地載・進的期權保護（紙上）：加到 2 張時買同數量期權（沽單 Call、好單 Put），行使價 = 當時價格 ± 1 × ATR20，14 日；
# 平倉時按模型價值賣回。估價 = Black-Scholes（r = 0），引伸波幅 = VHSI；買、賣各扣 max(2 點, 5% 權利金)。
# 回測：research/hsi_futures_range/dizai_options.py（八年 Sharpe 0.78 → 0.83、最大回撤 −HK$52.5 萬 → −HK$34.1 萬）。
DIZAI_OPTION = {"variant": "bold", "trig_lots": 2, "otm_atr": 1.0, "tenor_days": 14.0, "vhsi_symbol": "HK.800125"}
DIZAI_OPTION_BT = {"buys": 42, "net_cost_pts": -11849, "sharpe": 0.83, "sharpe_train": 0.84, "sharpe_test": 0.82,
                   "ann_hkd": 195873, "mdd_hkd": -341255, "calmar": 0.57,
                   "base": {"sharpe": 0.78, "sharpe_train": 0.84, "sharpe_test": 0.68, "ann_hkd": 269475, "mdd_hkd": -525388,
                            "calmar": 0.51}}


def dizai_file(symbol):
    return f"dizai/forward/{ARCHIVE_SAFE_RE.sub('_', symbol)}.json"


def _dz_bs(S, K, T, vol, call):
    """Black-Scholes（r = 0）。T 以年計；到期或沒有波幅 → 內在值。"""
    if T <= 1e-9 or not vol or vol <= 0:
        return max(0.0, S - K) if call else max(0.0, K - S)
    sd = vol * math.sqrt(T)
    d1 = (math.log(S / K) + 0.5 * sd * sd) / sd
    nd = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
    return S * nd(d1) - K * nd(d1 - sd) if call else K * nd(sd - d1) - S * nd(-d1)


def _dz_spread(prem):
    return max(2.0, 0.05 * prem)


def _dz_days(a, b):
    return (datetime.strptime(b, "%Y-%m-%d %H:%M:%S") - datetime.strptime(a, "%Y-%m-%d %H:%M:%S")).total_seconds() / 86400


def _dz_opt_value(opt, S, tk, vol):
    return _dz_bs(S, opt["K"], max(opt["tenor"] - _dz_days(opt["buy_tk"], tk), 0.0) / 365.0, vol or opt["vol"], opt["call"])


def futu_session_kbars(symbol, day, source):
    """[R137] 某交易日某週期的封存 K 線（source 如 futu_k_1m），只取有成交的，依時間排序。"""
    bars = []
    for d in _session_archive_days(day):
        bars += [b for b in gcs_read_json(archive_blob_name(source, symbol, d), []) if isinstance(b, dict)]
    out = {}
    for b in bars:
        if b.get("time_key") and to_float(b.get("volume")) and futu_session_of(b["time_key"], symbol) == day:
            row = {k: to_float(b.get(k)) for k in ("open", "high", "low", "close")}
            if all(v for v in row.values()):
                out[b["time_key"]] = {"time_key": b["time_key"], **row}
    return [out[k] for k in sorted(out)]


def dizai_day_ctx(rows, day):
    """day 開始前已知的量（rows = 交易日 K，按日期排序）：上日收市、ATR20（之前 20 日平均全日波幅）、過去 5 日升跌。
    之前不足 20 日 → None（不交易）。跟 research dizai_search.prepare／dizai_filters.day_features 同一個定義。"""
    prior = [r for r in rows if r["date"] < day]
    if len(prior) < 20:
        return None
    pc = prior[-1]["close"]
    return {"prev_day": prior[-1]["date"], "prev_close": pc,
            "atr": sum(r["high"] - r["low"] for r in prior[-20:]) / 20,
            "ret5": (pc / prior[-6]["close"] - 1) if len(prior) >= 6 else None}


def _dz_rsi_step(st, close, n=DIZAI_RSI_N):
    """Wilder RSI 逐根推進（跟 research rsi_avg_down.rsi_series 同一個起算法）。回傳這根收市後的 RSI（未夠數 → None）。"""
    if st.get("ag") is None:
        seed = st.setdefault("seed", [])
        seed.append(close)
        if len(seed) < n + 1:
            return None
        ag = sum(max(seed[i] - seed[i - 1], 0) for i in range(1, n + 1)) / n
        al = sum(max(seed[i - 1] - seed[i], 0) for i in range(1, n + 1)) / n
        st.pop("seed")
    else:
        d = close - st["last"]
        ag = (st["ag"] * (n - 1) + max(d, 0)) / n
        al = (st["al"] * (n - 1) + max(-d, 0)) / n
    st.update(ag=ag, al=al, last=close, value=100.0 if al == 0 else 100 - 100 / (1 + ag / al))
    return st["value"]


def _dz_pnl(pos, px):
    return pos["lots"] * pos["side"] * (px - pos["avg"]) - pos["paid"] - pos["lots"] * DIZAI_COST


def _dz_position_bar(pos, p, bar):
    """持倉中的一根 K 線：先處理不利方向（加倉可同一根多次、止蝕），加過倉的那根不算止賺；跳空越過掛單價以開市價成交
    （入場那根除外）。跟 research simulate_mg 同一套。回傳 None 或 (原因, 成交價)。"""
    side, o, h, l = pos["side"], bar["open"], bar["high"], bar["low"]
    first = pos["entry_tk"] == bar["time_key"]
    hit = (lambda lv: l <= lv) if side > 0 else (lambda lv: h >= lv)
    gap = lambda lv: o if (not first and side * (o - lv) < 0) else lv
    tp_ok = True
    while True:
        add_lv = pos["last"] - side * pos["step"] if pos["adds"] < len(p["add_lots"]) else None
        sl_lv = pos["avg"] - side * p["sl"]
        if add_lv is not None and hit(add_lv):
            px, q = gap(add_lv), p["add_lots"][pos["adds"]]
            pos["avg"] = (pos["avg"] * pos["lots"] + px * q) / (pos["lots"] + q)
            pos["lots"] += q
            pos["last"], pos["adds"], pos["paid"] = px, pos["adds"] + 1, pos["paid"] + q * DIZAI_COST
            pos["fills"].append({"time": bar["time_key"], "kind": "add", "price": round(px, 1), "lots": pos["lots"],
                                 "avg": round(pos["avg"], 1)})
            tp_ok = False
            continue
        if hit(sl_lv):
            return "sl", gap(sl_lv)
        break
    if tp_ok:
        tp_lv = pos["avg"] + side * p["tp"]
        if (h >= tp_lv) if side > 0 else (l <= tp_lv):
            return "tp", (o if (not first and side * (o - tp_lv) > 0) else tp_lv)
    return None


def dizai_new_state(start):
    return {"version": DIZAI_VERSION, "symbol": DIZAI_SYMBOL, "start": start, "rsi": {}, "last_bar": None,
            "last_sess": None, "variants": {k: {"pos": None, "pending": None, "last_open_sess": None, "trades": []}
                                            for k in DIZAI_VARIANTS}}


def _dz_hk_to_utc(tk, plus_min=1):
    """恒指 1 分 K 時間（香港）→ UTC 的收市時間。"""
    return datetime.strptime(tk, "%Y-%m-%d %H:%M:%S") - timedelta(hours=8) + timedelta(minutes=plus_min)


def dizai_nq_move(nq_fn, t0_tk, t1_tk):
    """[R140] Nasdaq 由 t0（恒指上一個交易日最後一根）到 t1（訊號那根）的升跌；只用已收完的 K 線。
    nq_fn(utc) → (收市價, 那根收市的 UTC 時間) 或 None。任何一端沒有數據或太舊 → None。"""
    if not nq_fn or not t0_tk:
        return None
    t0, t1 = _dz_hk_to_utc(t0_tk), _dz_hk_to_utc(t1_tk)
    a, b = nq_fn(t0), nq_fn(t1)
    if not a or not b or b[1] < t1 - timedelta(hours=24) or a[1] < t0 - timedelta(days=3):
        return None
    return b[0] / a[0] - 1


def dizai_advance(st, bars, ctx_fn, symbol=DIZAI_SYMBOL, vol_fn=None, nq_fn=None):
    """按時間逐根推進兩組（bars 已排序、而且都比 st['last_bar'] 新）。st['start'] 之前的交易日只推進 RSI（熱身）。
    vol_fn(time_key) → 引伸波幅（小數，例 0.2）：有就做地載・進的期權保護紙上計算（[R139]）。"""
    for bar in bars:
        tk = bar["time_key"]
        sess = futu_session_of(tk, symbol)
        same = st.get("last_sess") == sess
        if st.get("last_sess") and not same:                # [R140] 上一個交易日最後一根（Nasdaq 比較的起點）
            st["prev_sess_last"] = st["last_bar"]
        prev_rsi = st["rsi"].get("value")
        rsi = _dz_rsi_step(st["rsi"], bar["close"])
        is59 = tk[14:16] == "59"                            # [R145] 60 分 RSI：每小時 xx:59 那根收市
        r60 = prev60 = None
        same60 = False
        if is59:
            prev60 = st.setdefault("rsi60", {}).get("value")
            r60 = _dz_rsi_step(st["rsi60"], bar["close"])
            same60 = st.get("last60_sess") == sess
        trading = sess >= st["start"]
        ctx = ctx_fn(sess) if trading else None
        for key, p in DIZAI_VARIANTS.items():
            v = st["variants"].setdefault(key, {"pos": None, "pending": None, "last_open_sess": None, "trades": []})
            pend, v["pending"] = v.get("pending"), None
            if not trading:
                continue
            if pend and v["pos"] is None and pend["sess"] == sess:   # 訊號下一根開市入場（同一交易日）
                v["pos"] = {"side": pend["side"], "lots": 1, "avg": bar["open"], "last": bar["open"], "adds": 0,
                            "step": p["g_atr"] * pend["atr"], "paid": DIZAI_COST, "signal_tk": pend["tk"],
                            "entry_tk": tk, "entry": bar["open"], "chg": pend["chg"], "atr": pend["atr"],
                            "nq_move": pend.get("nq_move"),
                            "fills": [{"time": tk, "kind": "open", "price": bar["open"], "lots": 1, "avg": bar["open"]}]}
                v["last_open_sess"] = sess
                if key in DIZAI_NOTIFY:                                 # [R146] 落單格式通知
                    _dz_heng_notice(st, "open", tk, _dz_var_open_text(key, p, v["pos"]), prefix="dz")
            pos = v["pos"]
            if pos is not None:
                adds_before = pos["adds"]
                res = _dz_position_bar(pos, p, bar)
                if key in DIZAI_NOTIFY and pos["adds"] > adds_before:
                    adds_fills = [f_ for f_ in pos["fills"] if f_["kind"] == "add"][-(pos["adds"] - adds_before):]
                    for i_, f_ in enumerate(adds_fills):
                        n_add = adds_before + i_ + 1
                        snap = {**pos, "adds": n_add, "lots": f_["lots"], "avg": f_["avg"], "last": f_["price"]}
                        _dz_heng_notice(st, "add", tk, _dz_var_add_text(key, p, snap, p["add_lots"][n_add - 1], f_["price"]), prefix="dz")
                oc = DIZAI_OPTION
                if (key == oc["variant"] and vol_fn and "opt" not in pos and pos["lots"] >= oc["trig_lots"]
                        and vol_fn(tk)):                        # [R139] 加到 2 張：這根收市買期權（紙上）
                    vol, S, call = vol_fn(tk), bar["close"], pos["side"] < 0
                    K = S - pos["side"] * oc["otm_atr"] * pos.get("atr", pos["step"] / p["g_atr"])
                    prem = _dz_bs(S, K, oc["tenor_days"] / 365.0, vol, call)
                    pos["opt"] = {"call": call, "K": K, "buy_tk": tk, "lots": pos["lots"], "S": S, "vol": vol,
                                  "premium": prem, "cost": pos["lots"] * (prem + _dz_spread(prem)), "tenor": oc["tenor_days"]}
                if res:
                    reason, px = res
                    pos["fills"].append({"time": tk, "kind": reason, "price": round(px, 1), "lots": 0, "avg": round(pos["avg"], 1)})
                    trade = {"side": "買" if pos["side"] > 0 else "沽", "signal_tk": pos["signal_tk"],
                             "entry_tk": pos["entry_tk"], "entry": pos["entry"], "chg": pos["chg"], "nq_move": pos.get("nq_move"),
                             "exit_tk": tk, "exit": round(px, 1), "reason": reason, "lots": pos["lots"],
                             "adds": pos["adds"], "avg": round(pos["avg"], 1), "step": round(pos["step"], 1),
                             "pnl": round(_dz_pnl(pos, px), 1), "fills": pos["fills"]}
                    if "opt" in pos:                            # 平倉時按模型價值賣回
                        o_ = pos["opt"]
                        pe = _dz_opt_value(o_, bar["close"], tk, vol_fn(tk) if vol_fn else None)
                        proceeds = o_["lots"] * max(0.0, pe - (_dz_spread(pe) if pe > 0 else 0.0))
                        trade["opt"] = {**o_, "exit_tk": tk, "exit_value": pe, "pnl": proceeds - o_["cost"]}
                        trade["pnl_protected"] = round(trade["pnl"] + proceeds - o_["cost"], 1)
                    v["trades"].append(trade)
                    v["trades"] = v["trades"][-DIZAI_TRADES_KEEP:]
                    v["pos"] = None
                    if key in DIZAI_NOTIFY:
                        _dz_heng_notice(st, reason, tk, _dz_var_exit_text(key, trade, v["trades"]), prefix="dz")
            r_now, r_prev, ok_same = (r60, prev60, same60 and is59) if p.get("tf") == 60 else (rsi, prev_rsi, same)
            if (v["pos"] is None and ok_same and ctx and r_now is not None and r_prev is not None
                    and v.get("last_open_sess") != sess):
                chg = bar["close"] / ctx["prev_close"] - 1
                if p["trig"] == "cross":
                    hi_x, lo_x = r_prev <= 80 < r_now, r_prev >= 20 > r_now
                else:
                    hi_x, lo_x = r_prev >= 80 > r_now, r_prev <= 20 < r_now
                side = -1 if (hi_x and chg >= p["move"]) else (1 if (lo_x and chg <= -p["move"]) else 0)
                r5 = ctx.get("ret5")
                if side and p.get("run5") and r5 is not None and ((side < 0 and r5 >= p["run5"]) or (side > 0 and r5 <= -p["run5"])):
                    side = 0                                    # 過去 5 日已同方向走 ≥ 3%：不逆市
                nq_move = None
                if side and p.get("nq"):                        # [R140] Nasdaq 同方向走 → 不逆市
                    nq_move = dizai_nq_move(nq_fn, st.get("prev_sess_last"), tk)
                    if nq_move is not None and nq_move * (1 if side < 0 else -1) > 0:
                        side = 0
                if side:
                    v["pending"] = {"side": side, "sess": sess, "tk": tk, "atr": ctx["atr"], "chg": round(chg, 5),
                                    "nq_move": None if nq_move is None else round(nq_move, 5)}
        if is59:
            st["last60_sess"] = sess
        st["last_bar"], st["last_sess"] = tk, sess
    return st


def _dz_ctx_fn(rows):
    cache = {}

    def fn(day):
        if day not in cache:
            cache[day] = dizai_day_ctx(rows, day)
        return cache[day]
    return fn


def dizai_vol_fn():
    """[R139] 引伸波幅 = Futu 推送的最新 VHSI（HK.800125）÷ 100；拿不到 → None（不做期權紙上計算）。"""
    snap = read_futu_snapshot(DIZAI_OPTION["vhsi_symbol"])
    bars = snap.get("bars") if isinstance(snap, dict) else None
    v = to_float(bars[-1].get("close")) if bars else None
    return (lambda tk: v / 100.0) if v and 5 < v < 150 else None


def dizai_nq_fn():
    """[R140] Nasdaq 5 分 K（GCS 封存，紐約時間、收市時間）→ nq_fn(utc) = 該時間或之前最後一根收完的 (收市, UTC 時間)。"""
    cache = {}

    def bars_of(ny_day):
        if ny_day not in cache:
            rows = []
            for b in gcs_read_json(archive_blob_name("futu_k_5m", DIZAI_NQ_SYMBOL, ny_day), []):
                c, t = to_float((b or {}).get("close")), str((b or {}).get("time_key") or "")
                if c and len(t) >= 19:
                    utc = datetime.strptime(t[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=NY_TZ).astimezone(timezone.utc).replace(tzinfo=None)
                    rows.append((utc, c))
            cache[ny_day] = sorted(rows)
        return cache[ny_day]

    def fn(utc):
        ny = utc.replace(tzinfo=timezone.utc).astimezone(NY_TZ)
        for k in range(0, 5):                               # 由當天往前找（週末、假期）
            d = (ny - timedelta(days=k)).strftime("%Y-%m-%d")
            got = [(t, c) for t, c in bars_of(d) if t <= utc]
            if got:
                t, c = got[-1]
                return c, t
        return None
    return fn


def dizai_update(symbol=DIZAI_SYMBOL, now=None):
    """每包 1 分 K 到達：把新的、已收完的 1 分 K 逐根推進兩組前向測試。回傳警告清單。"""
    try:
        now = now or datetime.now(timezone.utc)
        today = futu_session_today(now, symbol)
        cur = gcs_read_json(dizai_file(symbol), {})
        fresh = not (isinstance(cur, dict) and cur.get("version") == DIZAI_VERSION)
        rows = futu_series_rows(symbol)
        base = datetime.strptime(today, "%Y-%m-%d")
        if fresh:                                           # 第一次：前兩個有數據的交易日用來熱身 RSI
            warm = [r["date"] for r in rows if r["date"] < today][-2:]
            days = warm + [today]
            last_bar = None
        else:
            last_bar = cur.get("last_bar")
            first = futu_session_of(last_bar, symbol) if last_bar else today
            start = max(datetime.strptime(first, "%Y-%m-%d"), base - timedelta(days=DIZAI_CATCHUP_DAYS))
            days = [(start + timedelta(days=k)).strftime("%Y-%m-%d") for k in range((base - start).days + 1)]
        bars = []
        for d in days:
            bars += futu_session_kbars(symbol, d, "futu_k_1m")
        bars = sorted({b["time_key"]: b for b in bars}.values(), key=lambda b: b["time_key"])
        if len(bars) < 2:
            return []
        newest = bars[-1]["time_key"]                       # 最新一根可能未收完：下一包才處理

        def mutate(existing):
            st = existing if (isinstance(existing, dict) and existing.get("version") == DIZAI_VERSION) else dizai_new_state(today)
            todo = [b for b in bars if b["time_key"] < newest and (not st.get("last_bar") or b["time_key"] > st["last_bar"])]
            if not todo:
                return None, 0
            dizai_advance(st, todo, _dz_ctx_fn(rows), symbol, vol_fn=dizai_vol_fn(), nq_fn=dizai_nq_fn())
            st["mark"] = {"time": bars[-1]["time_key"], "price": bars[-1]["close"]}
            st["updated_utc"] = fmt_utc()
            return st, len(todo)

        n = gcs_update(dizai_file(symbol), mutate, default_factory=dict)
        if n:
            log_event(f"⛰️ [地載陣] {symbol} 推進 {n} 根 1 分 K", component="dizai", symbol=symbol)
        dizai_heng_update(symbol, bars, rows, today)          # [R141] 地載・衡（獨立狀態檔）
        dizai_heng_flush(symbol)                              # [R142] Telegram 通知
        dizai_que_update(symbol, bars, rows, today)           # [R143] 地載・缺
        dizai_heng_flush(symbol, path=dizai_que_file(symbol))
        dizai_heng_flush(symbol, path=dizai_file(symbol))     # [R146] 穩60、進NQ 通知（存在地載陣狀態檔）
        dizai_tupo_update(symbol, bars, rows, today)          # [R145] 突破V
        dizai_heng_flush(symbol, path=dizai_tupo_file(symbol))
        return []
    except StorageError as exc:
        log_event(f"⚠️ [地載陣更新失敗] {exc}", severity="WARNING", component="dizai")
        return ["地載陣前向測試更新失敗（下一包會再算）"]


def dizai_state(symbol=DIZAI_SYMBOL):
    st = gcs_read_json(dizai_file(symbol), {})
    return st if isinstance(st, dict) and st.get("version") == DIZAI_VERSION else None


def dizai_stats(trades, p, field="pnl"):
    """field = "pnl"（只計期貨）或 "pnl_protected"（[R139] 連期權保護；沒有買期權的那筆用 pnl）。"""
    pnl = [t.get(field, t["pnl"]) for t in trades]
    eq = peak = mdd = 0.0
    for x in pnl:
        eq += x
        peak = max(peak, eq)
        mdd = min(mdd, eq - peak)
    wins = [x for x in pnl if x > 0]
    losses = [x for x in pnl if x <= 0]
    avg_w = sum(wins) / len(wins) if wins else None
    avg_l = -sum(losses) / len(losses) if losses else None
    return {"trades": len(pnl), "wins": len(wins), "win_rate": (len(wins) / len(pnl)) if pnl else None,
            "avg_win": avg_w, "avg_loss": avg_l, "rrr": (avg_w / avg_l) if avg_w and avg_l else None,
            "worst_rrr": (avg_w / (p["sl"] * (1 + sum(p["add_lots"])))) if avg_w else None,
            "n_sl": sum(1 for t in trades if t["reason"] == "sl"), "total_pts": round(sum(pnl), 1),
            "total_hkd": round(sum(pnl) * DIZAI_POINT_HKD), "max_dd_pts": round(mdd, 1)}


def dizai_plan(key, v, ctx, mark, today, vol_now=None):
    """今天這一組的策略：開閘線、5 日條件、現況、持倉的加倉／止賺／止蝕價位。"""
    p = DIZAI_VARIANTS[key]
    plan = {"key": key, "name": p["name"], "params": {**p, "add_lots": list(p["add_lots"])}}
    if ctx:
        pc = ctx["prev_close"]
        plan.update(prev_close=pc, prev_day=ctx["prev_day"], atr=round(ctx["atr"], 1), step=round(p["g_atr"] * ctx["atr"], 1),
                    gate_up=round(pc * (1 + p["move"])), gate_down=round(pc * (1 - p["move"])),
                    ret5=ctx.get("ret5"))
        r5 = ctx.get("ret5")
        plan["blocked"] = {"short": bool(p.get("run5") and r5 is not None and r5 >= p["run5"]),
                           "long": bool(p.get("run5") and r5 is not None and r5 <= -p["run5"])}
        if mark:
            plan["chg"] = mark["price"] / pc - 1
    plan["opened_today"] = v.get("last_open_sess") == today
    plan["pending"] = v.get("pending")
    pos = v.get("pos")
    if pos:
        side = pos["side"]
        nxt = pos["last"] - side * pos["step"] if pos["adds"] < len(p["add_lots"]) else None
        plan["position"] = {
            "side": "買" if side > 0 else "沽", "lots": pos["lots"], "avg": round(pos["avg"], 1), "entry": pos["entry"],
            "entry_tk": pos["entry_tk"], "adds": pos["adds"],
            "next_add": round(nxt, 1) if nxt is not None else None,
            "next_add_lots": p["add_lots"][pos["adds"]] if nxt is not None else None,
            "tp": round(pos["avg"] + side * p["tp"], 1), "sl": round(pos["avg"] - side * p["sl"], 1),
            "float_pts": round(_dz_pnl(pos, mark["price"]), 1) if mark else None,
            "loss_if_sl_now": round(-pos["lots"] * p["sl"] - pos["paid"] - pos["lots"] * DIZAI_COST, 1),
            "fills": pos["fills"]}
    oc = DIZAI_OPTION
    if key == oc["variant"]:                                # [R139] 期權保護（紙上）
        vol = vol_now
        opt = {"vol": vol, "tenor_days": oc["tenor_days"], "otm_atr": oc["otm_atr"], "trig_lots": oc["trig_lots"]}
        if pos and pos.get("opt"):
            o_ = pos["opt"]
            val = _dz_opt_value(o_, mark["price"], mark["time"], vol) if mark else None
            opt["held"] = {"type": "Call" if o_["call"] else "Put", "K": round(o_["K"]), "lots": o_["lots"],
                           "buy_tk": o_["buy_tk"], "premium": round(o_["premium"], 1), "cost_pts": round(o_["cost"], 1),
                           "value": round(val, 1) if val is not None else None,
                           "pnl_pts": round(o_["lots"] * val - o_["cost"], 1) if val is not None else None,
                           "expiry_days_left": round(max(o_["tenor"] - _dz_days(o_["buy_tk"], mark["time"]), 0), 1) if mark else None}
        elif pos and pos["lots"] < oc["trig_lots"] and plan["position"]["next_add"] is not None:
            S = plan["position"]["next_add"]
            call = pos["side"] < 0
            K = S - pos["side"] * oc["otm_atr"] * pos.get("atr", pos["step"] / p["g_atr"])
            lots = pos["lots"] + plan["position"]["next_add_lots"]
            prem = _dz_bs(S, K, oc["tenor_days"] / 365.0, vol, call) if vol else None
            opt["plan"] = {"at": round(S), "type": "Call" if call else "Put", "K": round(K), "lots": lots,
                           "premium_est": round(prem, 1) if prem is not None else None,
                           "cost_est_pts": round(lots * (prem + _dz_spread(prem)), 1) if prem is not None else None}
        plan["option"] = opt
    return plan


def dizai_data(symbol=DIZAI_SYMBOL, now=None):
    st = dizai_state(symbol)
    today = futu_session_today(now, symbol)
    rows = futu_series_rows(symbol)
    ctx = dizai_day_ctx(rows, today)
    base = {"symbol": symbol, "today": today, "backtest": DIZAI_BACKTEST,
            "variants": {k: {**p, "add_lots": list(p["add_lots"])} for k, p in DIZAI_VARIANTS.items()}}
    vf = dizai_vol_fn()
    vol_now = vf("") if vf else None
    base["vol_now"] = vol_now
    base["option_bt"] = DIZAI_OPTION_BT
    if not st:
        return {"status": "empty", **base, "heng": dizai_heng_data(symbol, now, rows), "que": dizai_que_data(symbol, now),
                "tupo": dizai_que_data(symbol, now, path=dizai_tupo_file(symbol)), "he": dizai_he_data(symbol),
                "plans": {k: dizai_plan(k, {}, ctx, None, today, vol_now) for k in DIZAI_VARIANTS}}
    mark = st.get("mark")
    out = {"status": "ok", **base, "start": st.get("start"), "last_bar": st.get("last_bar"), "mark": mark,
           "rsi": round(st["rsi"]["value"], 1) if st.get("rsi", {}).get("value") is not None else None,
           "plans": {}, "stats": {}, "trades": {}}
    nq_now = None
    if mark and st.get("prev_sess_last") and futu_session_of(mark["time"], symbol) == today:
        try:
            nq_now = dizai_nq_move(dizai_nq_fn(), st["prev_sess_last"], mark["time"])
        except StorageError:
            nq_now = None
    out["nq_now"] = nq_now
    out["heng"] = dizai_heng_data(symbol, now, rows)
    out["que"] = dizai_que_data(symbol, now)
    out["tupo"] = dizai_que_data(symbol, now, path=dizai_tupo_file(symbol))
    out["he"] = dizai_he_data(symbol)
    for k, p in DIZAI_VARIANTS.items():
        v = st["variants"].get(k) or {"pos": None, "pending": None, "last_open_sess": None, "trades": []}
        out["plans"][k] = dizai_plan(k, v, ctx, mark, today, vol_now)
        if p.get("nq"):                                      # [R140] 現在 Nasdaq 由上個恒指交易日收市至今的升跌
            m_ = out["nq_now"]
            out["plans"][k]["nq"] = {"move": m_, "block_short": m_ is not None and m_ > 0, "block_long": m_ is not None and m_ < 0}
        out["stats"][k] = dizai_stats(v["trades"], p)
        if k == DIZAI_OPTION["variant"]:
            out["stats"][k + "_protected"] = dizai_stats(v["trades"], p, "pnl_protected")
        out["trades"][k] = list(reversed(v["trades"]))[:200]
    return out


# ======== [R141] 地載・衡：滾動選參（選法 B）＋災難止蝕 ========
# 每年 1 月只用前兩年數據，由 1,280 組參數選「每年盈虧 ÷ 最深浮虧」最高的一組（research/hsi_futures_range/regime2.py）。
# trig：cross = RSI 剛進入超買／超賣區那根；confirm = 離開那根。move：當日相對上日收市升跌開閘。tp_pct：止賺 = 入場價 × %，
# 由平均成本起計。add_lots：每次加倉張數（() = 不加倉）；step_pct：加倉間距 = 入場價 × %（None = 0.75 × ATR20）。
# dstop_pct：災難止蝕 = 平均成本逆向該 %。同一時間只持一組倉；不限每日次數；不限持倉時間。
DIZAI_HENG_VERSION = 1
DIZAI_HENG_TAG = "【地載陣・衡】"                       # [R142] Telegram 訊息開頭
DIZAI_HENG_STALE_MIN = 60                              # [R142] 通知落後最新 K 線超過這麼多分鐘就不發
DIZAI_HENG_NOTICES_KEEP = 300
DIZAI_HENG_PICKS = {
    "2026": {"trig": "cross", "hi": 75, "lo": 25, "move": 0.02, "tp_pct": 0.003, "add_lots": (), "step_pct": None,
             "dstop_pct": 0.02, "train": "2024–2025"},
}
DIZAI_HENG_WF = [  # 滾動測試：每年用前兩年選參數（點 × 張，每點 HK$50）
    {"year": "2021", "pick": "轉向 75/25・升跌 ≥ 1%・止賺 0.5%・不加倉", "n": 179, "win": 0.79, "sl": 38, "pnl": -1952, "worst": 1043},
    {"year": "2022", "pick": "轉向 75/25・升跌 ≥ 1%・止賺 0.5%・加倉 1→5（間距 2%）", "n": 292, "win": 0.90, "sl": 28, "pnl": 7050, "worst": 1414},
    {"year": "2023", "pick": "轉向 75/25・升跌 ≥ 2%・止賺 0.3%・不加倉", "n": 70, "win": 0.87, "sl": 9, "pnl": 33, "worst": 472},
    {"year": "2024", "pick": "穿越 75/25・升跌 ≥ 2%・止賺 0.5%・不加倉", "n": 109, "win": 0.78, "sl": 24, "pnl": -504, "worst": 553},
    {"year": "2025", "pick": "穿越 85/15・升跌 ≥ 1%・止賺 0.5%・加倉 1→5（間距 1%）", "n": 48, "win": 0.96, "sl": 2, "pnl": 3397, "worst": 2111},
    {"year": "2026", "pick": "穿越 75/25・升跌 ≥ 2%・止賺 0.3%・不加倉", "n": 39, "win": 0.90, "sl": 3, "pnl": 1045, "worst": 533},
]


def dizai_heng_file(symbol):
    return f"dizai/heng/{ARCHIVE_SAFE_RE.sub('_', symbol)}.json"


def dizai_heng_params(day):
    p = DIZAI_HENG_PICKS.get(str(day)[:4])
    return {**p, "add_lots": list(p["add_lots"])} if p else None


def dizai_heng_new_state(start):
    return {"version": DIZAI_HENG_VERSION, "symbol": DIZAI_SYMBOL, "start": start, "rsi": {}, "last_bar": None,
            "last_sess": None, "pos": None, "pending": None, "trades": []}


def _dz_heng_bar(pos, bar):
    """持倉中的一根 K（跟 research rsi_basic.run_adds 同一套）：先不利方向——加倉（同一根可多次）、災難止蝕；
    加倉那根不止賺，加倉後下一根止賺不按跳空開市價成交；其他跳空越過掛單價以開市價成交（入場那根除外）。"""
    side, o, h, l = pos["side"], bar["open"], bar["high"], bar["low"]
    first = pos["entry_tk"] == bar["time_key"]
    no_gap_tp = first or pos.pop("tp_nogap_next", False)
    hit = (lambda lv: l <= lv) if side > 0 else (lambda lv: h >= lv)
    gap = lambda lv: o if (not first and side * (o - lv) < 0) else lv
    added = False
    while True:
        add_lv = pos["last"] - side * pos["step"] if pos["adds"] < len(pos["add_lots"]) else None
        sl_lv = pos["avg"] - side * pos["dstop_pct"] * pos["avg"] if pos.get("dstop_pct") else None
        if add_lv is not None and hit(add_lv):
            px, q = gap(add_lv), pos["add_lots"][pos["adds"]]
            pos["avg"] = (pos["avg"] * pos["lots"] + px * q) / (pos["lots"] + q)
            pos["lots"] += q
            pos["last"], pos["adds"] = px, pos["adds"] + 1
            pos["fills"].append({"time": bar["time_key"], "kind": "add", "price": round(px, 1), "lots": pos["lots"],
                                 "avg": round(pos["avg"], 1)})
            pos.setdefault("_adds_now", []).append((q, px))
            added = True
            continue
        if sl_lv is not None and hit(sl_lv):
            return "sl", gap(sl_lv)
        break
    if added:
        pos["tp_nogap_next"] = True
        return None
    tp_lv = pos["avg"] + side * pos["tp"]
    if (h >= tp_lv) if side > 0 else (l <= tp_lv):
        return "tp", (o if (not no_gap_tp and side * (o - tp_lv) > 0) else tp_lv)
    return None


def _dz_heng_rule_short(p):
    trig = "穿越" if p["trig"] == "cross" else "轉向"
    adds = "不加倉" if not p["add_lots"] else f"加倉至 {1 + sum(p['add_lots'])} 張"
    stop = f"止蝕 {p['dstop_pct'] * 100:g}%" if p.get("dstop_pct") else "不設止蝕"
    return f"{trig} {p['hi']}/{p['lo']}・升跌 ≥ {p['move'] * 100:g}%・止賺 {p['tp_pct'] * 100:g}%・{adds}・{stop}"


def _dz_heng_trig_text(p, side):
    if p["trig"] == "cross":
        return f"1 分 K RSI 向上穿 {p['hi']} → 沽 1 張" if side < 0 else f"1 分 K RSI 向下穿 {p['lo']} → 買 1 張"
    return f"1 分 K RSI 由 {p['hi']} 以上跌回 → 沽 1 張" if side < 0 else f"1 分 K RSI 由 {p['lo']} 以下升回 → 買 1 張"


def _dz_hold_text(a, b):
    try:
        mins = (datetime.strptime(b, "%Y-%m-%d %H:%M:%S") - datetime.strptime(a, "%Y-%m-%d %H:%M:%S")).total_seconds() / 60
    except ValueError:
        return "—"
    if mins < 60:
        return f"{mins:.0f} 分鐘"
    if mins < 24 * 60:
        return f"{mins / 60:.1f} 小時"
    return f"{mins / 1440:.1f} 日"


def _dz_heng_notice(st, kind, tk, text, prefix="heng"):
    n = st.setdefault("notice_seq", 0) + 1
    st["notice_seq"] = n
    st.setdefault("notices", []).append({"id": f"{prefix}:{n}", "kind": kind, "time": tk, "text": text, "sent": False})
    st["notices"] = st["notices"][-DIZAI_HENG_NOTICES_KEEP:]


def _dz_order_block(side, lots, tp, sl, nxt=None, nxt_lots=None, can_add=False):
    """[R146] 落單格式：止賺（限價）、止蝕（止損）、下次加倉（限價）。side = 持倉方向，lots = 實際張數。"""
    close = "沽出" if side > 0 else "買回"
    lines = [f"止賺：限價{close} {lots:g} 張 @ {tp:,.0f}" if tp is not None else "止賺：不設（收市平倉）",
             f"止蝕：止損{close} {lots:g} 張 @ {sl:,.0f}" if sl is not None else "止蝕：不設"]
    if nxt is not None:
        lines.append(f"下次加倉：限價{'買' if side > 0 else '沽'} {nxt_lots:g} 張 @ {nxt:,.0f}")
    else:
        lines.append("下次加倉：已加滿" if can_add else "下次加倉：不加倉")
    return lines


def _dz_combo_line(key):
    return {"heng": "組合：只計入地載・合（含衡）・衡 × 1",
            "que": "組合：地載・合兩個版本・缺 × 1",
            "tupo": "組合：地載・合兩個版本・突破V × 1",
            "steady60": "組合：地載・合兩個版本・穩60 × 2（張數已乘 2）",
            "bold_nq": "組合：地載・合兩個版本・進NQ × 1"}.get(key, "")


def _dz_exit_lines(tag, reason, side, lots, avg, exit_px, pnl, entry_tk, exit_tk, ys):
    head = {"tp": "✅ 止賺（紙上）", "sl": "🛑 止蝕（紙上）"}.get(reason, "🔚 收市平倉（紙上）")
    how = {"tp": "止賺限價單成交", "sl": "止蝕止損單成交"}.get(reason, "市價")
    return [f"{tag}{head}",
            f"平倉：{'沽出' if side > 0 else '買回'} {lots:g} 張 @ {exit_px:,.0f}（{how}；取消其餘掛單）",
            f"本筆：{'好倉' if side > 0 else '淡倉'}平均 {avg:,.0f} → {exit_px:,.0f}，{pnl:+,.0f} 點（HK${pnl * DIZAI_POINT_HKD:+,.0f}，已扣成本）"
            + (f"・持倉 {_dz_hold_text(entry_tk, exit_tk)}" if entry_tk else ""),
            f"今年累計：{len(ys)} 筆・勝 {sum(1 for t in ys if t['pnl'] > 0)}・{sum(t['pnl'] for t in ys):+,.0f} 點"]


def _dz_heng_open_text(pos):
    side, o = pos["side"], pos["entry"]
    tp, sl = pos["avg"] + side * pos["tp"], pos["avg"] * (1 - side * pos["dstop_pct"]) if pos.get("dstop_pct") else None
    p = pos.get("params") or {}
    nxt = pos["last"] - side * pos["step"] if pos["adds"] < len(pos["add_lots"]) else None
    lines = [f"{DIZAI_HENG_TAG}🔔 開倉（紙上）",
             f"落單：{'買' if side > 0 else '沽'} 1 張・市價（約 {o:,.0f}，{pos['entry_tk'][5:16]}）"]
    lines += _dz_order_block(side, 1, tp, sl, nxt, pos["add_lots"][0] if nxt is not None else None, bool(pos["add_lots"]))
    lines += [f"原因：當日{'升' if pos['chg'] > 0 else '跌'} {abs(pos['chg']) * 100:.2f}%（上日收 {pos.get('prev_close', 0):,.0f}）；"
              f"{_dz_heng_trig_text(p, side).split(' → ')[0] if p else 'RSI 訊號'}（{pos.get('rsi', 0):.1f}）"]
    if p:
        lines.append(f"今年規則：{_dz_heng_rule_short(p)}")
    lines += [_dz_combo_line("heng"), "⚠️ 紙上前向測試，不是落盤指示"]
    return "\n".join(lines)


def _dz_heng_add_text(pos, q, px):
    side = pos["side"]
    nxt = pos["last"] - side * pos["step"] if pos["adds"] < len(pos["add_lots"]) else None
    sl = pos["avg"] * (1 - side * pos["dstop_pct"]) if pos.get("dstop_pct") else None
    return "\n".join([f"{DIZAI_HENG_TAG}➕ 加倉（紙上）",
                      f"成交：{'買' if side > 0 else '沽'} +{q} 張 @ {px:,.0f}（加倉限價單）→ 共 {pos['lots']} 張，平均成本 {pos['avg']:,.0f}",
                      "改單：取消舊的止賺、止蝕，按新平均成本重掛："]
                     + _dz_order_block(side, pos["lots"], pos["avg"] + side * pos["tp"], sl, nxt,
                                       pos["add_lots"][pos["adds"]] if nxt is not None else None, True))


def _dz_heng_exit_text(trade, trades):
    yr = trade["exit_tk"][:4]
    ys = [t for t in trades if t["exit_tk"][:4] == yr]
    side = 1 if trade["side"] == "買" else -1
    return "\n".join(_dz_exit_lines(DIZAI_HENG_TAG, trade["reason"], side, trade["lots"], trade["avg"], trade["exit"], trade["pnl"],
                                    trade["entry_tk"], trade["exit_tk"], ys))


def _dz_heng_gate_text(p, side, price, chg, prev_close):
    o = price
    return "\n".join([f"{DIZAI_HENG_TAG}🚪 開閘提醒",
                      f"恒指即月 {price:,.0f}，當日{'升' if chg > 0 else '跌'} {abs(chg) * 100:.2f}%（上日收 {prev_close:,.0f}）",
                      f"預備：{_dz_heng_trig_text(p, side)}（現在不用掛單，等「🔔 開倉」通知才市價落單）",
                      f"屆時止賺約 {o * p['tp_pct']:,.0f} 點" + (f"・災難止蝕約 {o * p['dstop_pct']:,.0f} 點" if p.get("dstop_pct") else "・不設止蝕"),
                      "⚠️ 紙上前向測試，不是落盤指示"])


# [R146] 地載陣引擎裏要發通知的組別：標籤、份數（地載・合的權重，落單張數 = 每份張數 × 份數）
DIZAI_NOTIFY = {"steady60": ("【地載陣・穩60】", 2), "bold_nq": ("【地載陣・進NQ】", 1)}


def _dz_var_open_text(key, p, pos):
    tag, w = DIZAI_NOTIFY[key]
    side, o = pos["side"], pos["entry"]
    nxt = pos["last"] - side * pos["step"] if pos["adds"] < len(p["add_lots"]) else None
    lines = [f"{tag}🔔 開倉（紙上）",
             f"落單：{'買' if side > 0 else '沽'} {pos['lots'] * w:g} 張・市價（約 {o:,.0f}，{pos['entry_tk'][5:16]}）"]
    lines += _dz_order_block(side, pos["lots"] * w, pos["avg"] + side * p["tp"], pos["avg"] - side * p["sl"], nxt,
                             p["add_lots"][pos["adds"]] * w if nxt is not None else None, True)
    if p["trig"] == "confirm":
        why = "由 80 以上跌回" if side < 0 else "由 20 以下升回"
    else:
        why = "向上穿 80" if side < 0 else "向下穿 20"
    lines += [f"原因：當日{'升' if pos['chg'] > 0 else '跌'} {abs(pos['chg']) * 100:.2f}%；{'60 分 K' if p.get('tf') == 60 else '1 分 K'} RSI {why}"
              + ("；Nasdaq 未同方向" if p.get("nq") else ""),
              "可留倉過夜；隔日掛單失效的話，每朝按網頁價位重掛",
              _dz_combo_line(key), "⚠️ 紙上前向測試，不是落盤指示"]
    return "\n".join(lines)


def _dz_var_add_text(key, p, pos, q, px):
    tag, w = DIZAI_NOTIFY[key]
    side = pos["side"]
    nxt = pos["last"] - side * pos["step"] if pos["adds"] < len(p["add_lots"]) else None
    return "\n".join([f"{tag}➕ 加倉（紙上）",
                      f"成交：{'買' if side > 0 else '沽'} +{q * w:g} 張 @ {px:,.0f}（加倉限價單）→ 共 {pos['lots'] * w:g} 張，平均成本 {pos['avg']:,.0f}",
                      "改單：取消舊的止賺、止蝕，按新平均成本重掛："]
                     + _dz_order_block(side, pos["lots"] * w, pos["avg"] + side * p["tp"], pos["avg"] - side * p["sl"], nxt,
                                       p["add_lots"][pos["adds"]] * w if nxt is not None else None, True))


def _dz_var_exit_text(key, trade, trades):
    tag, w = DIZAI_NOTIFY[key]
    ys = [t for t in trades if t["exit_tk"][:4] == trade["exit_tk"][:4]]
    ys = [{"pnl": t["pnl"] * w} for t in ys]
    side = 1 if trade["side"] == "買" else -1
    return "\n".join(_dz_exit_lines(tag, trade["reason"], side, trade["lots"] * w, trade["avg"], trade["exit"], trade["pnl"] * w,
                                    trade["entry_tk"], trade["exit_tk"], ys) + [_dz_combo_line(key)])


def tg_send(text):
    """[R142] 直接發 Telegram（Cloud Run 環境變數 TG_BOT_TOKEN／TG_CHAT_ID）。沒設或失敗 → False。不記錄權杖。"""
    token, chat = os.environ.get("TG_BOT_TOKEN", "").strip(), os.environ.get("TG_CHAT_ID", "").strip()
    if not token or not chat:
        return False
    try:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", data={"chat_id": chat, "text": text}, timeout=10)
        return r.status_code == 200
    except Exception as exc:                               # 不印網址（含權杖）
        print(f"⚠️ [Telegram 發送失敗] {type(exc).__name__}", flush=True)
        return False


def tg_send_hk(text):
    """[R151] 富途持倉風險／總指揮通知用 @HC_HK_Signal_bot（TG_HK_BOT_TOKEN／TG_HK_CHAT_ID）；
    未設就退返 tg_send（TG_BOT_TOKEN，地載陣嘅 @HC_Gold_Signal_bot），唔會冇通知。不記錄權杖。"""
    token, chat = os.environ.get("TG_HK_BOT_TOKEN", "").strip(), os.environ.get("TG_HK_CHAT_ID", "").strip()
    if not token or not chat:
        return tg_send(text)
    try:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", data={"chat_id": chat, "text": text}, timeout=10)
        return r.status_code == 200
    except Exception as exc:                               # 不印網址（含權杖）
        print(f"⚠️ [Telegram（HK bot）發送失敗] {type(exc).__name__}", flush=True)
        return False


def tg_direct():
    return bool(os.environ.get("TG_BOT_TOKEN", "").strip() and os.environ.get("TG_CHAT_ID", "").strip())


def dizai_heng_flush(symbol, send=tg_send, path=None):
    """[R142] 推進後：太舊的通知標記不發；Cloud Run 可直接發 Telegram 就發未發的通知並標記。回傳發出數目。
    path：狀態檔（預設地載・衡；[R143] 地載・缺共用）。"""
    path = path or dizai_heng_file(symbol)
    st = gcs_read_json(path, {})
    notices = (st or {}).get("notices") or [] if isinstance(st, dict) else []
    last = (st or {}).get("last_bar") if isinstance(st, dict) else None
    if not notices or not last:
        return 0
    cut = (datetime.strptime(last, "%Y-%m-%d %H:%M:%S") - timedelta(minutes=DIZAI_HENG_STALE_MIN)).strftime("%Y-%m-%d %H:%M:%S")
    stale = {e["id"] for e in notices if not e.get("sent") and e.get("time", "") < cut}
    sent = set()
    if tg_direct():
        for e in notices:
            if not e.get("sent") and e["id"] not in stale and send(e["text"]):
                sent.add(e["id"])
    if not stale and not sent:
        return 0

    def mutate(existing):
        if not isinstance(existing, dict):
            return None, 0
        hit = 0
        for e in existing.get("notices") or []:
            if e.get("id") in sent and not e.get("sent"):
                e.update(sent=True, sent_utc=fmt_utc(), via="cloud_run"); hit += 1
            elif e.get("id") in stale and not e.get("sent"):
                e.update(sent=True, sent_utc=fmt_utc(), via="stale"); hit += 1
        return (existing, hit) if hit else (None, 0)

    gcs_update(path, mutate, default_factory=dict)
    return len(sent)


def dizai_heng_pending(symbol, path=None):
    """[R142] 給 report=signals（GitHub 排程代發）：Cloud Run 自己會發時不給，避免重複。"""
    if tg_direct() or symbol != DIZAI_SYMBOL:
        return []
    st = gcs_read_json(path or dizai_heng_file(symbol), {})
    return [{"id": e["id"], "text": e["text"]} for e in ((st or {}).get("notices") or [] if isinstance(st, dict) else [])
            if isinstance(e, dict) and not e.get("sent")]


def dizai_heng_ack(symbol, ids, path=None):
    def mutate(existing):
        if not isinstance(existing, dict):
            return None, 0
        hit = 0
        for e in existing.get("notices") or []:
            if e.get("id") in ids and not e.get("sent"):
                e.update(sent=True, sent_utc=fmt_utc(), via="github"); hit += 1
        return (existing, hit) if hit else (None, 0)
    return gcs_update(path or dizai_heng_file(symbol), mutate, default_factory=dict)


def dizai_heng_advance(st, bars, ctx_fn, symbol=DIZAI_SYMBOL):
    """逐根推進地載・衡（bars 已排序、都比 st['last_bar'] 新）。st['start'] 之前只推進 RSI。"""
    for bar in bars:
        tk = bar["time_key"]
        sess = futu_session_of(tk, symbol)
        same = st.get("last_sess") == sess
        prev_rsi = st["rsi"].get("value")
        rsi = _dz_rsi_step(st["rsi"], bar["close"])
        trading = sess >= st["start"]
        pend, st["pending"] = st.get("pending"), None
        if trading and pend and st["pos"] is None:            # 訊號下一根開市入場
            p, o = pend["params"], bar["open"]
            step = p["step_pct"] * o if p.get("step_pct") else 0.75 * pend["atr"]
            st["pos"] = {"side": pend["side"], "lots": 1, "avg": o, "last": o, "adds": 0, "entry": o, "entry_tk": tk,
                         "signal_tk": pend["tk"], "chg": pend["chg"], "rsi": pend["rsi"], "year": pend["year"],
                         "tp": p["tp_pct"] * o, "step": step, "add_lots": list(p["add_lots"]), "dstop_pct": p.get("dstop_pct"),
                         "prev_close": pend.get("prev_close"), "params": p,
                         "fills": [{"time": tk, "kind": "open", "price": o, "lots": 1, "avg": o}]}
            _dz_heng_notice(st, "open", tk, _dz_heng_open_text(st["pos"]))
        pos = st["pos"]
        if trading and pos is not None:
            res = _dz_heng_bar(pos, bar)
            for q, apx in pos.pop("_adds_now", []):
                _dz_heng_notice(st, "add", tk, _dz_heng_add_text(pos, q, apx))
            if res:
                reason, px = res
                pos["fills"].append({"time": tk, "kind": reason, "price": round(px, 1), "lots": 0, "avg": round(pos["avg"], 1)})
                st["trades"].append({"side": "買" if pos["side"] > 0 else "沽", "signal_tk": pos["signal_tk"], "entry_tk": pos["entry_tk"],
                                     "entry": pos["entry"], "chg": pos["chg"], "year": pos["year"], "exit_tk": tk, "exit": round(px, 1),
                                     "reason": reason, "lots": pos["lots"], "adds": pos["adds"], "avg": round(pos["avg"], 1),
                                     "pnl": round(pos["lots"] * pos["side"] * (px - pos["avg"]) - 2 * DIZAI_COST * pos["lots"], 1),
                                     "fills": pos["fills"]})
                st["trades"] = st["trades"][-DIZAI_TRADES_KEEP:]
                _dz_heng_notice(st, reason, tk, _dz_heng_exit_text(st["trades"][-1], st["trades"]))
                st["pos"] = None
        p = dizai_heng_params(sess) if trading else None
        ctx = ctx_fn(sess) if p else None
        if ctx and same:                                    # [R142] 開閘提醒：當日每個方向第一次到開閘線
            chg_now = bar["close"] / ctx["prev_close"] - 1
            g = st.get("gate") if (st.get("gate") or {}).get("sess") == sess else {"sess": sess}
            gside = -1 if chg_now >= p["move"] else (1 if chg_now <= -p["move"] else 0)
            key = "up" if gside < 0 else "down"
            if gside and not g.get(key):
                g[key] = tk
                _dz_heng_notice(st, "gate", tk, _dz_heng_gate_text(p, gside, bar["close"], chg_now, ctx["prev_close"]))
            st["gate"] = g
        if st["pos"] is None and same and ctx and rsi is not None and prev_rsi is not None:
            hi, lo = p["hi"], p["lo"]
            if p["trig"] == "cross":
                hi_x, lo_x = prev_rsi <= hi < rsi, prev_rsi >= lo > rsi
            else:
                hi_x, lo_x = prev_rsi >= hi > rsi, prev_rsi <= lo < rsi
            chg = bar["close"] / ctx["prev_close"] - 1
            side = -1 if (hi_x and chg >= p["move"]) else (1 if (lo_x and chg <= -p["move"]) else 0)
            if side:
                st["pending"] = {"side": side, "sess": sess, "tk": tk, "atr": ctx["atr"], "chg": round(chg, 5),
                                 "rsi": round(rsi, 1), "year": sess[:4], "params": p, "prev_close": ctx["prev_close"]}
        st["last_bar"], st["last_sess"] = tk, sess
    return st


def dizai_heng_update(symbol, bars, rows, today):
    """dizai_update 讀好的 1 分 K 順便推進地載・衡（獨立狀態檔）。回傳推進根數。"""
    newest = bars[-1]["time_key"]

    def mutate(existing):
        st = existing if (isinstance(existing, dict) and existing.get("version") == DIZAI_HENG_VERSION) else None
        warm = []
        if st is None:                                     # 第一次：前兩個有數據的交易日只用來熱身 RSI
            st = dizai_heng_new_state(today)
            for d in [r["date"] for r in rows if r["date"] < today][-2:]:
                warm += futu_session_kbars(symbol, d, "futu_k_1m")
        todo = sorted({b["time_key"]: b for b in warm + bars}.values(), key=lambda b: b["time_key"])
        todo = [b for b in todo if b["time_key"] < newest and (not st.get("last_bar") or b["time_key"] > st["last_bar"])]
        if not todo:
            return None, 0
        dizai_heng_advance(st, todo, _dz_ctx_fn(rows), symbol)
        st["mark"] = {"time": bars[-1]["time_key"], "price": bars[-1]["close"]}
        st["updated_utc"] = fmt_utc()
        return st, len(todo)

    return gcs_update(dizai_heng_file(symbol), mutate, default_factory=dict)


def dizai_heng_data(symbol=DIZAI_SYMBOL, now=None, rows=None):
    today = futu_session_today(now, symbol)
    rows = futu_series_rows(symbol) if rows is None else rows
    ctx = dizai_day_ctx(rows, today)
    p = dizai_heng_params(today)
    st = gcs_read_json(dizai_heng_file(symbol), {})
    st = st if isinstance(st, dict) and st.get("version") == DIZAI_HENG_VERSION else None
    out = {"today": today, "params": p, "picks": {y: {**v, "add_lots": list(v["add_lots"])} for y, v in DIZAI_HENG_PICKS.items()},
           "walk_forward": DIZAI_HENG_WF, "status": "ok" if st else "empty", "start": (st or {}).get("start"),
           "next_pick": f"{int(today[:4]) + 1}-01（用 {int(today[:4]) - 1}–{today[:4]} 兩年數據）"}
    mark = (st or {}).get("mark")
    if ctx and p:
        pc = ctx["prev_close"]
        out["gate"] = {"prev_day": ctx["prev_day"], "prev_close": pc, "up": round(pc * (1 + p["move"])), "down": round(pc * (1 - p["move"])),
                       "chg": (mark["price"] / pc - 1) if mark and futu_session_of(mark["time"], symbol) == today else None}
    out["rsi"] = round(st["rsi"]["value"], 1) if st and st.get("rsi", {}).get("value") is not None else None
    out["pending"] = (st or {}).get("pending")
    pos = (st or {}).get("pos")
    if pos:
        side = pos["side"]
        nxt = pos["last"] - side * pos["step"] if pos["adds"] < len(pos["add_lots"]) else None
        out["position"] = {"side": "買" if side > 0 else "沽", "lots": pos["lots"], "avg": round(pos["avg"], 1), "entry": pos["entry"],
                           "entry_tk": pos["entry_tk"], "tp": round(pos["avg"] + side * pos["tp"], 1),
                           "sl": round(pos["avg"] * (1 - side * pos["dstop_pct"]), 1) if pos.get("dstop_pct") else None,
                           "next_add": round(nxt, 1) if nxt is not None else None,
                           "float_pts": round(pos["lots"] * side * (mark["price"] - pos["avg"]) - 2 * DIZAI_COST * pos["lots"], 1) if mark else None}
    trades = (st or {}).get("trades") or []
    pnl = [t["pnl"] for t in trades]
    eq = peak = mdd = 0.0
    for x in pnl:
        eq += x; peak = max(peak, eq); mdd = min(mdd, eq - peak)
    out["stats"] = {"trades": len(pnl), "wins": sum(1 for x in pnl if x > 0), "n_sl": sum(1 for t in trades if t["reason"] == "sl"),
                    "win_rate": (sum(1 for x in pnl if x > 0) / len(pnl)) if pnl else None, "total_pts": round(sum(pnl), 1),
                    "total_hkd": round(sum(pnl) * DIZAI_POINT_HKD), "max_dd_pts": round(mdd, 1)}
    out["trades"] = list(reversed(trades))[:200]
    return out


def _dz_heng_rule(p):
    if not p:
        return "今年的參數未選定（每年 1 月用前兩年數據選）：今年暫停開新倉。"
    trig = (f"RSI 向上穿 {p['hi']} → 沽；向下穿 {p['lo']} → 買" if p["trig"] == "cross"
            else f"RSI 由 {p['hi']} 以上跌回 → 沽；由 {p['lo']} 以下升回 → 買")
    adds = ("不加倉（1 張）" if not p["add_lots"] else
            f"每逆向 {p['step_pct'] * 100:g}% 加 {p['add_lots'][0]} 張，最多 {1 + sum(p['add_lots'])} 張" if p.get("step_pct")
            else f"每逆向 0.75 × ATR20 加 1 張，最多 {1 + sum(p['add_lots'])} 張")
    return (f"當日升跌 ≥ {p['move'] * 100:g}% 才開閘；1 分 K {trig}（下一分鐘開市入場）；{adds}；"
            f"止賺 = 平均成本 ± 入場價 {p['tp_pct'] * 100:g}%；"
            + (f"災難止蝕 = 平均成本逆向 {p['dstop_pct'] * 100:g}%。" if p.get("dstop_pct") else "不設止蝕。")
            + f"（{p['train']} 兩年數據選出）")


def _dz_heng_html(h):
    p = h.get("params")
    g = h.get("gate")
    st = h["stats"]
    if g and p:
        chg = g.get("chg")
        status = ("持倉中" if h.get("position") else
                  "訊號已出：下一分鐘開市入場" if h.get("pending") else
                  "已開閘：等 RSI 訊號" if chg is not None and abs(chg) >= p["move"] else
                  f"未開閘：升跌未夠 {p['move'] * 100:g}%")
        today_html = (f"<p>狀態：<b>{esc(status)}</b>　現時升跌 <span class='{pnl_class(chg)}'>{_dz_n(chg * 100 if chg is not None else None, '{:+.2f}%')}</span>"
                      f"（上日 {esc(g['prev_day'])} 收市 {_dz_n(g['prev_close'])}）・RSI {_dz_n(h.get('rsi'), '{:.1f}')}</p>"
                      f"<table><tr><th style='width:130px'>升開閘線</th><td><b>{_dz_n(g['up'])}</b> 或以上才考慮沽</td></tr>"
                      f"<tr><th>跌開閘線</th><td><b>{_dz_n(g['down'])}</b> 或以下才考慮買</td></tr>"
                      f"<tr><th>止賺</th><td>約 {_dz_n(g['prev_close'] * p['tp_pct'])} 點（入場價 × {p['tp_pct'] * 100:g}%）</td></tr>"
                      + (f"<tr><th>災難止蝕</th><td>約 {_dz_n(g['prev_close'] * p['dstop_pct'])} 點（平均成本 × {p['dstop_pct'] * 100:g}%）</td></tr>"
                         if p.get("dstop_pct") else "<tr><th>止蝕</th><td>不設</td></tr>") + "</table>")
    else:
        today_html = "<p class='muted'>" + ("今年參數未選定，暫停開新倉。" if not p else "交易日 K 未夠 20 日，今天不交易。") + "</p>"
    pos = h.get("position")
    if pos:
        today_html += (f"<div class='level-box' style='margin-top:12px; border-left:4px solid {'#dc3545' if pos['side'] == '沽' else '#198754'};'>"
                       f"<div class='card-title'>目前持倉（紙上，{esc(pos['entry_tk'][5:16])} 入場 {_dz_n(pos['entry'])}）</div>"
                       f"<div><b>{esc(pos['side'])} × {pos['lots']}</b>　平均成本 {_dz_n(pos['avg'])}　浮動 "
                       f"<span class='{pnl_class(pos['float_pts'])}'>{_dz_n(pos['float_pts'], '{:+,.0f}')} 點</span></div>"
                       f"<div style='margin-top:6px'>止賺 <b>{_dz_n(pos['tp'])}</b>　災難止蝕 <b>{_dz_n(pos['sl'])}</b>"
                       + (f"　下次加倉 <b>{_dz_n(pos['next_add'])}</b>" if pos.get("next_add") else "") + "</div></div>")
    wr = st.get("win_rate")
    fwd = (f"<div class='grid' style='margin-bottom:10px'>"
           f"<div class='card'><div class='card-title'>前向：已平倉</div><div class='card-value'>{st['trades']}</div><div class='card-desc'>止蝕 {st['n_sl']} 次</div></div>"
           f"<div class='card'><div class='card-title'>勝率</div><div class='card-value'>{_dz_n(wr * 100 if wr is not None else None, '{:.1f}%')}</div></div>"
           f"<div class='card'><div class='card-title'>總盈虧</div><div class='card-value {pnl_class(st['total_pts'])}'>{st['total_pts']:+,.0f} 點</div>"
           f"<div class='card-desc'>HK${st['total_hkd']:+,}・回撤 {st['max_dd_pts']:,.0f}</div></div></div>")
    zh = {"open": "入場", "add": "加倉", "tp": "止賺", "sl": "止蝕"}
    rows = "".join(f"<tr><td>{esc(t['entry_tk'][5:16])}</td><td>{esc(t['side'])}</td><td>{t['lots']}</td>"
                   f"<td>{esc(zh.get(t['reason'], t['reason']))} {esc(t['exit_tk'][5:16])} {t['exit']:,.0f}</td>"
                   f"<td class='{pnl_class(t['pnl'])}'>{t['pnl']:+,.0f}</td></tr>" for t in h["trades"][:30])
    trades_html = (f"<div class='scroll'><table><tr><th>入場</th><th>方向</th><th>最多張</th><th>出場</th><th>點</th></tr>{rows}</table></div>"
                   if rows else "<p class='muted'>前向測試還沒有已平倉的交易。</p>")
    wf = "".join(f"<tr><td>{w['year']}</td><td style='font-size:12px'>{esc(w['pick'])}</td><td>{w['n']}</td><td>{w['win']:.0%}</td>"
                 f"<td>{w['sl']}</td><td class='{pnl_class(w['pnl'])}'>{w['pnl']:+,}</td><td>{w['worst']:,}</td></tr>" for w in h["walk_forward"])
    tot = sum(w["pnl"] for w in h["walk_forward"])
    return f"""
    <div class='section' style='border-top:5px solid #0d6efd'>
      <h2>⚖️ 地載・衡　<span class='muted' style='font-size:13px'>滾動選參・災難止蝕・每年 1 月換參數</span></h2>
      <p style='font-size:13px'>每年 1 月只用<b>前兩年</b>數據，由 1,280 組參數（RSI 上下限、穿越／轉向、升跌開閘、止賺 %、加倉、災難止蝕）
        選「每年盈虧 ÷ 最深浮虧」最高的一組，用一整年；持倉沿用開倉時的參數。目的不是賺最多，而是<b>輸得起</b>。</p>
      <p style='font-size:13px'><b>{esc((h.get('today') or '')[:4])} 年規則</b>：{esc(_dz_heng_rule(p))}　下一次換參數：{esc(h['next_pick'])}</p>
      <h3 style='font-size:15px'>📅 今日策略</h3>{today_html}
      <h3 style='font-size:15px; margin-top:18px'>📒 前向測試（{esc(h.get('start') or '未開始')} 起）</h3>{fwd}{trades_html}
      <h3 style='font-size:15px; margin-top:18px'>🧪 滾動測試（每年只用前兩年選參數，點 × 張）</h3>
      <div class='scroll'><table><tr><th>年份</th><th>當年參數</th><th>筆數</th><th>勝率</th><th>止蝕</th><th>盈虧</th><th>最深浮虧</th></tr>{wf}</table></div>
      <p class='muted' style='font-size:12px'>2021–2026 合計 {tot:+,} 點（每年約 {tot / 5.78:+,.0f} 點、HK${tot / 5.78 * DIZAI_POINT_HKD:+,.0f}）；
        兩年虧損（2021、2024）。每筆優勢很薄，成本或滑價稍高就會蝕掉；2% 止蝕遇上跳空可能虧得更多。</p>
    </div>"""


# ======== [R143] 地載・缺：開市跳空突破（研究 open_breakout2.py 最穩一組）========
DIZAI_QUE_VERSION = 1
DIZAI_QUE_TAG = "【地載陣・缺】"
DIZAI_QUE = {"gap": 0.005, "x": 0.0025, "rsi_hi": 70, "rsi_lo": 30, "day_start": 9 * 60 + 15, "day_end": 16 * 60 + 30,
             "filter": "gap_nq", "nq_opp": True, "tp_r": None, "tag": DIZAI_QUE_TAG, "prefix": "que", "notify": True}
DIZAI_QUE_BT = {"n": 154, "win": 0.383, "avg_win": 303, "avg_loss": 119, "ann": 823, "mdd": -1076, "sharpe": 0.71,
                "phases": {"2018-10–2020": 0.61, "2021–2023": 0.79, "2024–": 0.69},
                "by_year": {"2018": (14, 799), "2019": (17, 616), "2020": (35, 131), "2021": (15, 1267), "2022": (31, 1934),
                            "2023": (6, -304), "2024": (14, 956), "2025": (12, 1280), "2026": (10, -57)}}


def dizai_que_file(symbol):
    return f"dizai/que/{ARCHIVE_SAFE_RE.sub('_', symbol)}.json"


def _dz_hhmm(tk):
    return int(tk[11:13]) * 60 + int(tk[14:16])


def _dz_in_day(tk):
    m = _dz_hhmm(tk)
    return DIZAI_QUE["day_start"] <= m <= DIZAI_QUE["day_end"]


def dizai_que_new_state(start):
    return {"version": DIZAI_QUE_VERSION, "symbol": DIZAI_SYMBOL, "start": start, "rsi": {}, "last_bar": None,
            "last_sess": None, "prev_day_last": None, "day": None, "pos": None, "trades": []}


def dizai_que_nq(nq_fn, t0_tk, t1_tk):
    """Nasdaq 由上日日市最後一根收市（t0）到今日第一根日市 K 開市（t1）的升跌；跟 research dizai_cross.us_move 同一套。"""
    if not nq_fn or not t0_tk:
        return None
    t0, t1 = _dz_hk_to_utc(t0_tk, 1), _dz_hk_to_utc(t1_tk, 0)
    a, b = nq_fn(t0), nq_fn(t1)
    if not a or not b or b[1] < t1 - timedelta(hours=24) or a[1] < t0 - timedelta(days=3):
        return None
    return b[0] / a[0] - 1


def _dz_que_close(st, tk, px, reason, cfg=None):
    cfg = cfg or DIZAI_QUE
    pos = st["pos"]
    side = pos["side"]
    pnl = round(side * (px - pos["entry"]) - 2 * DIZAI_COST, 1)
    st["trades"].append({"side": "買" if side > 0 else "沽", "entry_tk": pos["entry_tk"], "entry": round(pos["entry"], 1),
                         "exit_tk": tk, "exit": round(px, 1), "reason": reason, "pnl": pnl, "gap": pos.get("gap"), "nq": pos.get("nq")})
    st["trades"] = st["trades"][-DIZAI_TRADES_KEEP:]
    if cfg.get("notify", True):
        ys = [t for t in st["trades"] if t["exit_tk"][:4] == tk[:4]]
        _dz_heng_notice(st, reason, tk, "\n".join(
            _dz_exit_lines(cfg["tag"], reason, side, 1, pos["entry"], px, pnl, pos["entry_tk"], tk, ys) + [_dz_combo_line(cfg["prefix"])]),
            prefix=cfg["prefix"])
    st["pos"] = None


def dizai_que_advance(st, bars, ctx_fn, nq_move_fn, symbol=DIZAI_SYMBOL, cfg=None, vhsi_fn=None):
    """逐根推進開市突破類策略（地載・缺；[R145] 突破V 用 cfg=DIZAI_TUPO＋vhsi_fn）。
    nq_move_fn(上日日市最後一根 tk, 今日第一根日市 tk) → Nasdaq 升跌或 None；vhsi_fn(交易日) → (上日 VHSI, 一年 75 分位) 或 None。"""
    q = cfg or DIZAI_QUE
    note = q.get("notify", True)
    for bar in bars:
        tk = bar["time_key"]
        sess = futu_session_of(tk, symbol)
        prev_rsi = st["rsi"].get("value")
        _dz_rsi_step(st["rsi"], bar["close"])
        trading = sess >= st["start"]
        in_day = _dz_in_day(tk)
        day = st.get("day")
        if st["pos"] is not None and (not in_day or (day or {}).get("sess") != sess):   # 日市已過：用最後一根日市收市平倉
            _dz_que_close(st, day["last_tk"], day["last_close"], "close", q)
        if in_day and (day is None or day.get("sess") != sess):    # 今日第一根日市 K
            if day is not None and day.get("last_tk"):
                st["prev_day_last"] = day["last_tk"]
            ctx = ctx_fn(sess) if trading else None
            day = {"sess": sess, "ref": bar["open"], "first_tk": tk, "done": False, "ok": False}
            if ctx and q.get("filter") == "vhsi":
                vv = vhsi_fn(sess) if vhsi_fn else None
                day.update(prev_close=ctx["prev_close"], gap=round(bar["open"] / ctx["prev_close"] - 1, 5),
                           vhsi=None if vv is None else round(vv[0], 2), vhsi_p75=None if vv is None else round(vv[1], 2))
                day["ok"] = vv is not None and vv[0] > vv[1]
                if day["ok"] and note:                              # [R146] 突破V：今日開閘，預先掛 OCO
                    up, dn = bar["open"] * (1 + q["x"]), bar["open"] * (1 - q["x"])
                    dist = 2 * q["x"] * bar["open"]
                    _dz_heng_notice(st, "gate", tk, "\n".join([
                        f"{q['tag']}🚪 今日開閘",
                        f"上日 VHSI {vv[0]:.2f}（一年 75 分位 {vv[1]:.2f}）；開市 {bar['open']:,.0f}",
                        f"掛 OCO：買入止損 1 張 @ {up:,.0f}；沽出止損 1 張 @ {dn:,.0f}（一張成交即取消另一張）",
                        f"成交後：止蝕掛另一邊突破位；止賺 = 入場 ± {dist:,.0f} 點；16:29 未出場就市價平倉",
                        _dz_combo_line(q["prefix"]), "⚠️ 紙上前向測試，不是落盤指示"]), prefix=q["prefix"])
            elif ctx:
                gap = bar["open"] / ctx["prev_close"] - 1
                nq = nq_move_fn(st.get("prev_day_last"), tk) if st.get("prev_day_last") else None
                day.update(gap=round(gap, 5), nq=None if nq is None else round(nq, 5), prev_close=ctx["prev_close"])
                day["ok"] = abs(gap) >= q["gap"] and nq is not None
                if day["ok"] and note:
                    allow = "沽" if nq > 0 else "買"
                    up, dn = bar["open"] * (1 + q["x"]), bar["open"] * (1 - q["x"])
                    _dz_heng_notice(st, "gate", tk, "\n".join([
                        f"{q['tag']}🚪 今日符合條件",
                        f"開市 {bar['open']:,.0f}，跳空 {gap * 100:+.2f}%（上日收 {ctx['prev_close']:,.0f}）；Nasdaq 隔夜 {nq * 100:+.2f}%",
                        (f"只做向下突破：跌穿 {dn:,.0f} 就沽 1 張（先升穿 {up:,.0f} 則今日不做）" if allow == "沽"
                         else f"只做向上突破：升穿 {up:,.0f} 就買 1 張（先跌穿 {dn:,.0f} 則今日不做）"),
                        f"可預先掛：{'沽出' if allow == '沽' else '買入'}止損單 1 張 @ {(dn if allow == '沽' else up):,.0f}"
                        f"（先{'升穿' if allow == '沽' else '跌穿'} {(up if allow == '沽' else dn):,.0f} 就取消）；或等「🔔 開倉」通知才市價落單",
                        f"止蝕約 {bar['open'] * 2 * q['x']:,.0f} 點（對面），不設止賺，日市收市平倉",
                        _dz_combo_line(q["prefix"]), "⚠️ 紙上前向測試，不是落盤指示"]), prefix=q["prefix"])
            st["day"] = day
        if in_day and day and day.get("sess") == sess:
            pos = st["pos"]
            if pos is None and not day["done"] and day["ok"]:
                up, dn = day["ref"] * (1 + q["x"]), day["ref"] * (1 - q["x"])
                hu, ld = bar["high"] >= up, bar["low"] <= dn
                if hu or ld:
                    day["done"] = True                          # 每日只看第一次突破
                    brk = 0 if (hu and ld) else (1 if hu else -1)
                    ok = bool(brk)
                    if ok and q.get("nq_opp"):
                        ok = day["nq"] * brk < 0
                    if ok and q.get("rsi_hi") is not None:
                        ok = prev_rsi is not None and ((brk > 0 and prev_rsi < q["rsi_hi"]) or (brk < 0 and prev_rsi > q["rsi_lo"]))
                    if ok:
                        lv = up if brk > 0 else dn
                        px = bar["open"] if brk * (bar["open"] - lv) > 0 else lv
                        dist = 2 * q["x"] * day["ref"]
                        st["pos"] = pos = {"side": brk, "entry": px, "entry_tk": tk, "sl": px - brk * dist,
                                           "tp": px + brk * q["tp_r"] * dist if q.get("tp_r") else None,
                                           "gap": day.get("gap"), "nq": day.get("nq")}
                        if note:
                            if q.get("filter") == "vhsi":
                                head = [f"{q['tag']}🔔 開倉（紙上）",
                                        f"成交：{'買' if brk > 0 else '沽'} 1 張 @ {px:,.0f}（{'買入' if brk > 0 else '沽出'}止損單觸發，{tk[5:16]}）；取消另一張",
                                        "改單：掛以下兩張："]
                                why = []
                            else:
                                head = [f"{q['tag']}🔔 開倉（紙上）",
                                        f"落單：{'買' if brk > 0 else '沽'} 1 張・市價（約 {px:,.0f}，{tk[5:16]}）"]
                                why = [f"原因：開市跳空 {day['gap'] * 100:+.2f}%、Nasdaq 隔夜 {day['nq'] * 100:+.2f}%，{'升' if brk > 0 else '跌'}穿開市 ±0.25%"
                                       + (f"（RSI {prev_rsi:.1f}）" if prev_rsi is not None else "")]
                            _dz_heng_notice(st, "open", tk, "\n".join(
                                head + _dz_order_block(brk, 1, pos["tp"], pos["sl"]) + why
                                + ["16:29 未出場就市價平倉", _dz_combo_line(q["prefix"]), "⚠️ 紙上前向測試，不是落盤指示"]), prefix=q["prefix"])
                        if (bar["low"] <= pos["sl"]) if brk > 0 else (bar["high"] >= pos["sl"]):   # 入場那根先查止蝕
                            _dz_que_close(st, tk, pos["sl"], "sl", q)
                    day["last_tk"], day["last_close"] = tk, bar["close"]
                    if _dz_hhmm(tk) >= q["day_end"] and st["pos"] is not None:
                        _dz_que_close(st, tk, bar["close"], "close", q)
                    st["last_bar"], st["last_sess"] = tk, sess
                    continue
            if pos is not None and pos["entry_tk"] != tk:
                side = pos["side"]
                if (bar["low"] <= pos["sl"]) if side > 0 else (bar["high"] >= pos["sl"]):
                    px = bar["open"] if side * (bar["open"] - pos["sl"]) < 0 else pos["sl"]
                    _dz_que_close(st, tk, px, "sl", q)
                elif pos.get("tp") is not None and ((bar["high"] >= pos["tp"]) if side > 0 else (bar["low"] <= pos["tp"])):
                    px = bar["open"] if side * (bar["open"] - pos["tp"]) > 0 else pos["tp"]
                    _dz_que_close(st, tk, px, "tp", q)
            day["last_tk"], day["last_close"] = tk, bar["close"]
            if _dz_hhmm(tk) >= q["day_end"] and st["pos"] is not None:
                _dz_que_close(st, tk, bar["close"], "close", q)
        st["last_bar"], st["last_sess"] = tk, sess
    return st


def dizai_que_update(symbol, bars, rows, today):
    newest = bars[-1]["time_key"]
    nq_fn = dizai_nq_fn()

    def mutate(existing):
        st = existing if (isinstance(existing, dict) and existing.get("version") == DIZAI_QUE_VERSION) else None
        warm = []
        if st is None:
            st = dizai_que_new_state(today)
            for d in [r["date"] for r in rows if r["date"] < today][-2:]:
                warm += futu_session_kbars(symbol, d, "futu_k_1m")
        todo = sorted({b["time_key"]: b for b in warm + bars}.values(), key=lambda b: b["time_key"])
        todo = [b for b in todo if b["time_key"] < newest and (not st.get("last_bar") or b["time_key"] > st["last_bar"])]
        if not todo:
            return None, 0
        dizai_que_advance(st, todo, _dz_ctx_fn(rows), lambda a, b: dizai_que_nq(nq_fn, a, b), symbol)
        st["mark"] = {"time": bars[-1]["time_key"], "price": bars[-1]["close"]}
        st["updated_utc"] = fmt_utc()
        return st, len(todo)

    return gcs_update(dizai_que_file(symbol), mutate, default_factory=dict)


def dizai_que_data(symbol=DIZAI_SYMBOL, now=None, path=None):
    st = gcs_read_json(path or dizai_que_file(symbol), {})
    st = st if isinstance(st, dict) and st.get("version") == DIZAI_QUE_VERSION else None
    today = futu_session_today(now, symbol)
    out = {"today": today, "status": "ok" if st else "empty", "start": (st or {}).get("start"), "rules": DIZAI_QUE, "backtest": DIZAI_QUE_BT}
    day = (st or {}).get("day")
    out["day"] = day if day and day.get("sess") == today else None
    mark = (st or {}).get("mark")
    pos = (st or {}).get("pos")
    if pos:
        out["position"] = {"side": "買" if pos["side"] > 0 else "沽", "entry": pos["entry"], "entry_tk": pos["entry_tk"], "sl": round(pos["sl"], 1),
                           "float_pts": round(pos["side"] * (mark["price"] - pos["entry"]) - 2 * DIZAI_COST, 1) if mark else None}
    trades = (st or {}).get("trades") or []
    pnl = [t["pnl"] for t in trades]
    eq = peak = mdd = 0.0
    for x_ in pnl:
        eq += x_; peak = max(peak, eq); mdd = min(mdd, eq - peak)
    out["stats"] = {"trades": len(pnl), "wins": sum(1 for x_ in pnl if x_ > 0), "win_rate": (sum(1 for x_ in pnl if x_ > 0) / len(pnl)) if pnl else None,
                    "n_sl": sum(1 for t in trades if t["reason"] == "sl"), "total_pts": round(sum(pnl), 1),
                    "total_hkd": round(sum(pnl) * DIZAI_POINT_HKD), "max_dd_pts": round(mdd, 1)}
    out["trades"] = list(reversed(trades))[:100]
    return out


def _dz_que_html(qd):
    q, bt, st = qd["rules"], qd["backtest"], qd["stats"]
    day = qd.get("day")
    if day and day.get("gap") is not None:
        nq = day.get("nq")
        if day.get("ok"):
            side = "沽" if nq > 0 else "買"
            lv = day["ref"] * (1 - q["x"]) if side == "沽" else day["ref"] * (1 + q["x"])
            other = day["ref"] * (1 + q["x"]) if side == "沽" else day["ref"] * (1 - q["x"])
            status = ("已入場" if qd.get("position") else "今日已完成" if day.get("done") else
                      f"等突破：{'跌穿' if side == '沽' else '升穿'} <b>{lv:,.0f}</b> 就{side}；先{'升穿' if side == '沽' else '跌穿'} {other:,.0f} 則今日不做")
        else:
            status = "今日不符合條件（" + ("跳空未夠 0.5%" if abs(day["gap"]) < q["gap"] else "沒有 Nasdaq 隔夜數據") + "）"
        today_html = (f"<p>今日開市 {_dz_n(day['ref'])}，跳空 <span class='{pnl_class(day['gap'])}'>{day['gap'] * 100:+.2f}%</span>"
                      f"（上日收 {_dz_n(day.get('prev_close'))}）；Nasdaq 隔夜 "
                      + (f"<span class='{pnl_class(nq)}'>{nq * 100:+.2f}%</span>" if nq is not None else "—") + f"</p><p>狀態：{status}</p>")
    else:
        today_html = "<p class='muted'>今日日市未開或未有數據（09:15 開市後判斷）。</p>"
    pos = qd.get("position")
    if pos:
        today_html += (f"<div class='level-box' style='margin-top:10px; border-left:4px solid {'#dc3545' if pos['side'] == '沽' else '#198754'};'>"
                       f"<b>{esc(pos['side'])} × 1</b>　{esc(pos['entry_tk'][5:16])} 入場 {_dz_n(pos['entry'])}　止蝕 <b>{_dz_n(pos['sl'])}</b>　浮動 "
                       f"<span class='{pnl_class(pos['float_pts'])}'>{_dz_n(pos['float_pts'], '{:+,.0f}')} 點</span>（日市收市平倉）</div>")
    wr = st.get("win_rate")
    zh = {"sl": "止蝕", "close": "收市"}
    rows = "".join(f"<tr><td>{esc(t['entry_tk'][5:16])}</td><td>{esc(t['side'])}</td><td>{t['entry']:,.0f}</td>"
                   f"<td>{esc(zh.get(t['reason'], t['reason']))} {t['exit']:,.0f}</td><td class='{pnl_class(t['pnl'])}'>{t['pnl']:+,.0f}</td></tr>"
                   for t in qd["trades"][:30])
    years = "".join(f"<td>{y}<br><span class='{pnl_class(v[1])}'>{v[1]:+,}</span><br><span class='muted'>{v[0]} 筆</span></td>"
                    for y, v in bt["by_year"].items())
    return f"""
    <div class='section' style='border-top:5px solid #b45309'>
      <h2>🕳️ 地載・缺　<span class='muted' style='font-size:13px'>開市跳空突破・Nasdaq 反向・RSI 不追極端・每日最多一筆</span></h2>
      <p style='font-size:13px'>規則：日市 09:15 開市相對上日收市跳空 ≥ {q['gap'] * 100:g}%，而且有 Nasdaq 隔夜數據（上日日市收市 → 今日開市）才開閘；
        開市後先升穿或跌穿開市價 ±{q['x'] * 100:g}% 那邊就是突破方向，<b>方向要跟 Nasdaq 隔夜相反</b>、入場前一分鐘 RSI 不在極端
        （買 &lt; {q['rsi_hi']}、沽 &gt; {q['rsi_lo']}）才入場 1 張；止蝕在對面（開市價 ∓ {q['x'] * 100:g}%，距離約 0.5%），不設止賺，日市 16:30 收市平倉。</p>
      <h3 style='font-size:15px'>📅 今日</h3>{today_html}
      <h3 style='font-size:15px; margin-top:16px'>📒 前向測試（{esc(qd.get('start') or '未開始')} 起）</h3>
      <div class='grid' style='margin-bottom:10px'>
        <div class='card'><div class='card-title'>已平倉</div><div class='card-value'>{st['trades']}</div><div class='card-desc'>止蝕 {st['n_sl']} 次</div></div>
        <div class='card'><div class='card-title'>勝率</div><div class='card-value'>{_dz_n(wr * 100 if wr is not None else None, '{:.1f}%')}</div></div>
        <div class='card'><div class='card-title'>總盈虧</div><div class='card-value {pnl_class(st['total_pts'])}'>{st['total_pts']:+,.0f} 點</div>
          <div class='card-desc'>HK${st['total_hkd']:+,}・回撤 {st['max_dd_pts']:,.0f}</div></div></div>
      {f"<div class='scroll'><table><tr><th>入場</th><th>方向</th><th>入場價</th><th>出場</th><th>點</th></tr>{rows}</table></div>" if rows else "<p class='muted'>前向測試還沒有已平倉的交易。</p>"}
      <h3 style='font-size:15px; margin-top:16px'>🧪 回測（2018-10 至 2026-10，1 張大期）</h3>
      <p style='font-size:13px'>{bt['n']} 筆（每年約 19 筆）、勝率 {bt['win']:.0%}、平均贏 {bt['avg_win']} 點／輸 {bt['avg_loss']} 點；每年約 +{bt['ann']:,} 點、
        最大回撤 {bt['mdd']:,} 點、Sharpe {bt['sharpe']}（三段 {'／'.join(f'{v}' for v in bt['phases'].values())}）。
        504 組篩選組合中挑出，有選擇偏差；交易少，統計上未算可靠。</p>
      <div class='scroll'><table style='font-size:12px; text-align:center'><tr>{years}</tr></table></div>
    </div>"""


# ======== [R145] 突破V（開市突破 ＋ VHSI 篩選）與 🧩 地載・合 ========
DIZAI_TUPO = {**DIZAI_QUE, "filter": "vhsi", "nq_opp": False, "rsi_hi": None, "rsi_lo": None, "gap": None, "tp_r": 1,
              "tag": "【地載陣・突破V】", "prefix": "tupo", "notify": True}
DIZAI_TUPO_BT = {"n": 506, "win": 0.561, "avg_win": 113, "avg_loss": 113, "ann": 870, "mdd": -1823, "sharpe": 0.97,
                 "by_year": {"2018": 176, "2019": 633, "2020": 2252, "2021": 1525, "2022": -498, "2023": 173, "2024": 146, "2025": 1037, "2026": 1558}}
DIZAI_VHSI_CSV_URL = os.environ.get(
    "DIZAI_VHSI_CSV_URL",
    "https://raw.githubusercontent.com/ai93560137/20260918/claude/gcp-trading-v12-rewrite-bz75t2/canary/data_external/vhsi_daily.csv")
DIZAI_VHSI_GCS = "dizai/vhsi_daily.json"
DIZAI_VHSI_SYMBOL = "HK.800125"
DIZAI_VHSI_REFRESH_SEC = 6 * 3600
DIZAI_HE = {"ex": {"name": "地載・合（不含衡）", "w": {"que": 1, "tupo": 1, "steady60": 2, "bold_nq": 1}},
            "in": {"name": "地載・合（含衡）", "w": {"que": 1, "tupo": 1, "steady60": 2, "bold_nq": 1, "heng": 1}}}
DIZAI_HE_BT = {"ex": {"ann": 3656, "mdd": -1807, "sharpe": 1.69, "train": 1.46, "test": 2.02,
                      "by_year": {"2021": 3987, "2022": 4623, "2023": 1869, "2024": 4836, "2025": 3583, "2026": 2261}},
               "in": {"ann": 5227, "mdd": -3445, "sharpe": 1.44, "train": 1.25, "test": 1.75,
                      "by_year": {"2021": 1920, "2022": 11788, "2023": 1852, "2024": 4381, "2025": 6980, "2026": 3331}}}
DIZAI_HE_PART_ZH = {"que": "缺", "tupo": "突破V", "steady60": "穩60", "bold_nq": "進NQ", "heng": "衡"}


def dizai_tupo_file(symbol):
    return f"dizai/tupo/{ARCHIVE_SAFE_RE.sub('_', symbol)}.json"


def _pct_linear(vals, q):
    """跟 numpy.percentile 預設（linear）一樣。"""
    v = sorted(vals)
    if not v:
        return None
    k = (len(v) - 1) * q / 100.0
    f = int(math.floor(k))
    c = min(f + 1, len(v) - 1)
    return v[f] + (v[c] - v[f]) * (k - f)


_dz_vhsi_mem = {"ts": 0.0, "rows": None}


def dizai_vhsi_history():
    """[(日期, 收市)]：repo CSV（GCS 快取，6 小時更新一次）＋ 富途 VHSI 5 分 K 封存補 CSV 之後的日子。記憶體再快取 10 分鐘。"""
    if _dz_vhsi_mem["rows"] is not None and now_ts() - _dz_vhsi_mem["ts"] < 600:
        return _dz_vhsi_mem["rows"]
    cached = gcs_read_json(DIZAI_VHSI_GCS, {})
    rows = cached.get("rows") if isinstance(cached, dict) else None
    if not rows or now_ts() - float(cached.get("ts") or 0) > DIZAI_VHSI_REFRESH_SEC:
        try:
            r = requests.get(DIZAI_VHSI_CSV_URL, timeout=8)
            if r.ok:
                fresh = []
                for line in r.text.splitlines()[1:]:
                    parts = line.split(",")
                    if len(parts) >= 5 and parts[4]:
                        c = to_float(parts[4])
                        if c and 5 < c < 150:
                            fresh.append([parts[0], c])
                if len(fresh) > 300:
                    rows = fresh
                    gcs_write_text(DIZAI_VHSI_GCS, json.dumps({"ts": now_ts(), "rows": rows}))
        except Exception as exc:                                  # 抓不到就用 GCS 舊副本
            print(f"⚠️ [VHSI 歷史抓取失敗] {type(exc).__name__}", flush=True)
    rows = [tuple(x) for x in (rows or [])]
    last = rows[-1][0] if rows else "0000"
    base = datetime.now(timezone.utc).astimezone(HK_TZ) if "HK_TZ" in globals() else datetime.now(timezone.utc) + timedelta(hours=8)
    for k in range(10, -1, -1):                                   # 富途封存補最近 10 日
        d = (base - timedelta(days=k)).strftime("%Y-%m-%d")
        if d <= last:
            continue
        bars = gcs_read_json(archive_blob_name("futu_k_5m", DIZAI_VHSI_SYMBOL, d), [])
        closes = [to_float((b or {}).get("close")) for b in bars if isinstance(b, dict)]
        closes = [c for c in closes if c and 5 < c < 150]
        if closes:
            rows.append((d, closes[-1]))
    _dz_vhsi_mem.update(ts=now_ts(), rows=rows)
    return rows


def dizai_vhsi_fn(rows):
    """交易日 d → (d 之前最後一個 VHSI 收市, 包含它的過去 252 日 75 分位)；不足 252 日 → None。"""
    dates = [r[0] for r in rows]

    def fn(day):
        i = bisect.bisect_left(dates, day) - 1
        if i < 251:
            return None
        w = [r[1] for r in rows[i - 251:i + 1]]
        return rows[i][1], _pct_linear(w, 75)
    return fn


def dizai_tupo_update(symbol, bars, rows, today):
    newest = bars[-1]["time_key"]
    vfn = dizai_vhsi_fn(dizai_vhsi_history())

    def mutate(existing):
        st = existing if (isinstance(existing, dict) and existing.get("version") == DIZAI_QUE_VERSION) else None
        warm = []
        if st is None:
            st = dizai_que_new_state(today)
            for d in [r["date"] for r in rows if r["date"] < today][-2:]:
                warm += futu_session_kbars(symbol, d, "futu_k_1m")
        todo = sorted({b["time_key"]: b for b in warm + bars}.values(), key=lambda b: b["time_key"])
        todo = [b for b in todo if b["time_key"] < newest and (not st.get("last_bar") or b["time_key"] > st["last_bar"])]
        if not todo:
            return None, 0
        dizai_que_advance(st, todo, _dz_ctx_fn(rows), lambda a, b: None, symbol, cfg=DIZAI_TUPO, vhsi_fn=vfn)
        st["mark"] = {"time": bars[-1]["time_key"], "price": bars[-1]["close"]}
        st["updated_utc"] = fmt_utc()
        return st, len(todo)

    return gcs_update(dizai_tupo_file(symbol), mutate, default_factory=dict)


def _dz_he_parts(symbol=DIZAI_SYMBOL):
    """各成份 {名: {"trades": [{pnl, exit_tk, entry_tk}], "pos": (side, lots) 或 None, "started": bool}}。"""
    out = {}
    dz = dizai_state(symbol) or {}
    for k in ("steady60", "bold_nq"):
        v = (dz.get("variants") or {}).get(k) or {}
        ps = v.get("pos")
        out[k] = {"trades": v.get("trades") or [], "pos": (ps["side"], ps["lots"]) if ps else (0, 0), "started": bool(dz)}
    for k, path in (("que", dizai_que_file(symbol)), ("tupo", dizai_tupo_file(symbol)), ("heng", dizai_heng_file(symbol))):
        st = gcs_read_json(path, {})
        st = st if isinstance(st, dict) and st.get("version") else {}
        ps = st.get("pos")
        out[k] = {"trades": st.get("trades") or [], "pos": (ps["side"], ps.get("lots", 1)) if ps else (0, 0), "started": bool(st)}
    return out


def dizai_he_data(symbol=DIZAI_SYMBOL, parts=None):
    parts = parts if parts is not None else _dz_he_parts(symbol)
    res = {}
    for key, cfg in DIZAI_HE.items():
        w = cfg["w"]
        events = sorted(((t["exit_tk"], t["pnl"] * w[k], k) for k in w for t in parts[k]["trades"]), key=lambda e: e[0])
        eq = peak = mdd = 0.0
        for _, x, _ in events:
            eq += x; peak = max(peak, eq); mdd = min(mdd, eq - peak)
        net = sum(w[k] * parts[k]["pos"][0] * parts[k]["pos"][1] for k in w)
        res[key] = {"name": cfg["name"], "weights": w, "trades": len(events), "total_pts": round(eq, 1), "total_hkd": round(eq * DIZAI_POINT_HKD),
                    "max_dd_pts": round(mdd, 1), "net_lots": net,
                    "parts": {k: {"zh": DIZAI_HE_PART_ZH[k], "w": w[k], "side": parts[k]["pos"][0], "lots": parts[k]["pos"][1],
                                  "pnl": round(sum(t["pnl"] for t in parts[k]["trades"]) * w[k], 1), "n": len(parts[k]["trades"]),
                                  "started": parts[k]["started"]} for k in w},
                    "backtest": DIZAI_HE_BT[key]}
    return res


def _dz_he_html(he):
    cols = ""
    for key in ("ex", "in"):
        d = he[key]
        bt = d["backtest"]
        def now_txt(p):
            if not p["started"]:
                return "未開始"
            if not p["side"]:
                return "空手"
            return ("<b class=pos>做多</b>" if p["side"] > 0 else "<b class=neg>做空</b>") + f" {p['lots'] * p['w']:g} 張"
        rows = "".join(
            f"<tr><td>{esc(p['zh'])} × {p['w']}</td><td>{now_txt(p)}</td>"
            f"<td>{p['n']}</td><td class='{pnl_class(p['pnl'])}'>{p['pnl']:+,.0f}</td></tr>" for p in d["parts"].values())
        net = d["net_lots"]
        years = "、".join(f"{y} {v:+,}" for y, v in bt["by_year"].items())
        cols += f"""
        <div class='card' style='min-width:0'>
          <div class='card-title'>{esc(d['name'])}</div>
          <div class='card-value {pnl_class(d['total_pts'])}'>{d['total_pts']:+,.0f} 點</div>
          <div class='card-desc'>前向 {d['trades']} 筆・HK${d['total_hkd']:+,}・回撤 {d['max_dd_pts']:,.0f}・現時淨倉
            <b class='{pnl_class(net)}'>{'空手' if not net else f'{net:+g} 張'}</b></div>
          <div class='scroll' style='margin-top:8px'><table style='font-size:12px'><tr><th>成份 × 份</th><th>現時</th><th>筆</th><th>點（× 份）</th></tr>{rows}</table></div>
          <div class='muted' style='font-size:12px; margin-top:6px'>回測 2021 起：每年 +{bt['ann']:,} 點、最大回撤 {bt['mdd']:,}、Sharpe {bt['sharpe']}
            （2021–23 {bt['train']}／2024 起 {bt['test']}）<br>逐年 {esc(years)}</div>
        </div>"""
    return f"""
    <div class='section' style='border-top:5px solid #0f766e'>
      <h2>🧩 地載・合　<span class='muted' style='font-size:13px'>整體組合・兩個版本並排比較</span></h2>
      <p style='font-size:13px'>五個成份都會發「落單格式」Telegram（方向、張數、市價或掛單價、止賺、止蝕、下次加倉；穩60 張數已乘 2 份）。
        五個成份的每日盈虧互相幾乎無關（相關系數 −0.06 至 0.05），合在一起回撤互相抵消。
        「不含衡」= 缺 × 1 ＋ 突破V × 1 ＋ 穩60 × 2 ＋ 進NQ × 1；「含衡」再加地載・衡 × 1。份數只用 2021–2023 年挑選。
        合併盈虧按平倉時間累計（點 × 份數，每點 HK$50）。注意：缺、突破V、穩60、進NQ 的條件是看過全期數據定的，回測 2024 起並非完全樣本外。</p>
      <div class='grid' style='grid-template-columns:repeat(auto-fit,minmax(300px,1fr))'>{cols}</div>
    </div>"""


def _dz_tupo_html(td):
    st = td["stats"]
    day = td.get("day")
    if day and day.get("vhsi") is not None:
        status = ("今日開閘：VHSI 偏高" if day.get("ok") else "今日不做：VHSI 未高過一年 75 分位")
        today = (f"<p>上日 VHSI {day['vhsi']:.2f}（一年 75 分位 {day['vhsi_p75']:.2f}）・開市 {_dz_n(day['ref'])}・{status}"
                 + (f"；升穿 <b>{day['ref'] * 1.0025:,.0f}</b> 買、跌穿 <b>{day['ref'] * 0.9975:,.0f}</b> 沽（先到那邊），止蝕對面、1R 止賺、收市平倉" if day.get("ok") else "") + "</p>")
    else:
        today = "<p class='muted'>今日日市未開或沒有 VHSI 歷史（09:15 開市後判斷）。</p>"
    pos = td.get("position")
    if pos:
        today += (f"<p><b class='{'neg' if pos['side'] == '沽' else 'pos'}'>{esc(pos['side'])} × 1</b>　{esc(pos['entry_tk'][5:16])} 入場 {_dz_n(pos['entry'])}"
                  f"　止蝕 {_dz_n(pos['sl'])}　浮動 <span class='{pnl_class(pos['float_pts'])}'>{_dz_n(pos['float_pts'], '{:+,.0f}')} 點</span></p>")
    bt = DIZAI_TUPO_BT
    return f"""
    <div class='section' style='border-top:5px solid #7c3aed'>
      <h2>⚡ 突破V　<span class='muted' style='font-size:13px'>開市突破 ±0.25%・上日 VHSI 高於一年 75 分位・1R 止賺・收市平倉（地載・合成份）</span></h2>
      {today}
      <p style='font-size:13px'>前向：{st['trades']} 筆、勝率 {_dz_n(st['win_rate'] * 100 if st.get('win_rate') is not None else None, '{:.1f}%')}、
        總盈虧 <span class='{pnl_class(st['total_pts'])}'>{st['total_pts']:+,.0f} 點</span>（HK${st['total_hkd']:+,}）。
        回測 2018-10 起：{bt['n']} 筆、勝率 {bt['win']:.0%}、每年 +{bt['ann']} 點、最大回撤 {bt['mdd']:,}、Sharpe {bt['sharpe']}。</p>
    </div>"""


def _dz_n(x, spec="{:,.0f}"):
    return "—" if x is None else spec.format(x)


def _dz_option_html(k, data):
    """[R139] 地載・進的期權保護（紙上）。"""
    oc = DIZAI_OPTION
    if k != oc["variant"]:
        return ""
    opt = (data["plans"].get(k) or {}).get("option") or {}
    vol = data.get("vol_now")
    bt = DIZAI_OPTION_BT
    sp = data.get("stats", {}).get(k + "_protected")
    lines = [f"規則：持倉加到 {oc['trig_lots']} 張時，買同數量的期權——沽單買<b>認購（Call）</b>、好單買<b>認沽（Put）</b>；"
             f"行使價 = 當時價格 ± {oc['otm_atr']:g} × 過去 20 日平均全日波幅（價外，取最接近的上市行使價），約 {oc['tenor_days']:.0f} 日後到期；"
             "平倉（止賺或止蝕）時一併賣出。"]
    lines.append(f"估價：Black-Scholes，引伸波幅用 VHSI（現在 {_dz_n(vol * 100 if vol else None, '{:.1f}')}），買賣各扣 max(2 點, 5%) 差價——只是估算，實際以報價為準。")
    if opt.get("held"):
        h = opt["held"]
        lines.append(f"<b>已買（紙上）</b>：{h['type']} 行使價 {h['K']:,} × {h['lots']} 張，{esc(h['buy_tk'][5:16])} 買入每張 {h['premium']:,.0f} 點；"
                     f"現值約 {_dz_n(h['value'], '{:,.0f}')} 點、期權盈虧 <span class='{pnl_class(h['pnl_pts'])}'>{_dz_n(h['pnl_pts'], '{:+,.0f}')} 點</span>，"
                     f"剩約 {_dz_n(h['expiry_days_left'], '{:.0f}')} 日到期")
    elif opt.get("plan"):
        pl = opt["plan"]
        lines.append(f"<b>預備</b>：如價格到 {pl['at']:,}（加到 {pl['lots']} 張），就買 {pl['type']} 行使價約 {pl['K']:,} × {pl['lots']} 張，"
                     f"估計每張 {_dz_n(pl['premium_est'], '{:,.0f}')} 點（共約 {_dz_n(pl['cost_est_pts'], '{:,.0f}')} 點）")
    if sp and sp["trades"]:
        lines.append(f"前向（連期權）：{sp['trades']} 筆、總盈虧 <span class='{pnl_class(sp['total_pts'])}'>{sp['total_pts']:+,.0f} 點</span>（HK${sp['total_hkd']:+,}）")
    lines.append(f"八年回測：Sharpe {bt['base']['sharpe']} → <b>{bt['sharpe']}</b>（前五年 {bt['sharpe_train']}／後三年 {bt['sharpe_test']}），"
                 f"最大回撤 −HK${-bt['base']['mdd_hkd']:,} → <b>−HK${-bt['mdd_hkd']:,}</b>，年化 HK${bt['base']['ann_hkd']:,} → HK${bt['ann_hkd']:,}"
                 f"（八年買 {bt['buys']} 次、期權淨成本約 {-bt['net_cost_pts']:,} 點）")
    return ("<div class='level-box' style='margin-top:14px; border-left:4px solid #6f42c1;'><div class='card-title'>🛡️ 期權保護（紙上）</div>"
            + "".join(f"<div style='font-size:13px; margin-top:4px'>{x}</div>" for x in lines) + "</div>")


def _dz_nq_row(p, plan):
    """[R140] Nasdaq 篩選那一行。"""
    if not p.get("nq"):
        return ""
    nq = plan.get("nq") or {}
    m_ = nq.get("move")
    now = ("（現在沒有數據：Nasdaq 推送未到或今日未開市，沒有數據時照做）" if m_ is None else
           f"現在 Nasdaq 由上個恒指交易日收市至今 <b class='{pnl_class(m_)}'>{m_ * 100:+.2f}%</b>"
           + ("，<span class='neg'>今天升 2% 也不沽</span>" if nq.get("block_short") else "")
           + ("，<span class='neg'>今天跌 2% 也不買</span>" if nq.get("block_long") else ""))
    return (f"<tr><th>Nasdaq 篩選</th><td>同一段時間 Nasdaq <b>同方向</b>走（恒指升、Nasdaq 也升）就不逆市；"
            f"沒走或反方向才照 RSI 做。{now}</td></tr>")


def _dz_variant_html(k, data):
    p = DIZAI_VARIANTS[k]
    plan = data["plans"][k]
    bt = DIZAI_BACKTEST[k]
    st = data.get("stats", {}).get(k) or dizai_stats([], p)
    max_lots = 1 + sum(p["add_lots"])
    color = {"steady": "#198754", "bold": "#d97706", "steady_nq": "#0d9488", "bold_nq": "#6f42c1", "steady60": "#2563eb"}.get(k, "#6c757d")
    # 今日策略
    if plan.get("prev_close") is None:
        today_html = "<p class='muted'>交易日 K 未夠 20 日，今天不交易。</p>"
    else:
        blk = plan.get("blocked") or {}
        chg = plan.get("chg")
        status = ("持倉中" if plan.get("position") else
                  f"訊號已出：下一分鐘開市{'買' if (plan.get('pending') or {}).get('side', 0) > 0 else '沽'} 1 張" if plan.get("pending") else
                  "今天已開過倉（每日最多 1 組）" if plan.get("opened_today") else
                  "已開閘：等 RSI 訊號" if chg is not None and abs(chg) >= p["move"] else "未開閘：升跌未夠 2%")
        trig_zh = "由 80 以上跌回 80 以下" if p["trig"] == "confirm" else "向上穿 80"
        trig_zh_l = "由 20 以下升回 20 以上" if p["trig"] == "confirm" else "向下穿 20"
        today_html = f"""
        <p>狀態：<b>{esc(status)}</b>　現時升跌 <span class='{pnl_class(chg)}'>{_dz_n(chg * 100 if chg is not None else None, '{:+.2f}%')}</span>
           （上日 {esc(plan.get('prev_day') or '')} 收市 {_dz_n(plan['prev_close'])}）</p>
        <table>
          <tr><th style='width:130px'>升 2% 開閘線</th><td><b>{_dz_n(plan['gate_up'])}</b> 或以上，RSI {trig_zh} → 沽 1 張"""\
            + (" <span class='neg'>（今天不沽：過去 5 日已升 ≥ 3%）</span>" if blk.get("short") else "") + f"""</td></tr>
          <tr><th>跌 2% 開閘線</th><td><b>{_dz_n(plan['gate_down'])}</b> 或以下，RSI {trig_zh_l} → 買 1 張"""\
            + (" <span class='neg'>（今天不買：過去 5 日已跌 ≥ 3%）</span>" if blk.get("long") else "") + f"""</td></tr>
          {_dz_nq_row(p, plan)}
          <tr><th>加倉間距</th><td>{_dz_n(plan['step'])} 點（{p['g_atr']} × 過去 20 日平均全日波幅 {_dz_n(plan['atr'])}）：逆向一次加 1 張、再逆向加 2 張</td></tr>
          <tr><th>出場</th><td>平均成本有利 {p['tp']:.0f} 點全平（止賺）；平均成本逆向 {p['sl']:.0f} 點全平（止蝕，4 張約 −{p['sl'] * max_lots:,.0f} 點）</td></tr>
        </table>"""
    pos = plan.get("position")
    if pos:
        today_html += f"""
        <div class='level-box' style='margin-top:12px; border-left:4px solid {'#dc3545' if pos['side'] == '沽' else '#198754'};'>
          <div class='card-title'>目前持倉（紙上，{esc(pos['entry_tk'][5:16])} 入場 {_dz_n(pos['entry'])}）</div>
          <div><b>{esc(pos['side'])} × {pos['lots']}</b>　平均成本 {_dz_n(pos['avg'])}　浮動 <span class='{pnl_class(pos['float_pts'])}'>{_dz_n(pos['float_pts'], '{:+,.0f}')} 點</span></div>
          <div style='margin-top:6px'>止賺 <b>{_dz_n(pos['tp'])}</b>　止蝕 <b>{_dz_n(pos['sl'])}</b>"""\
            + (f"　下次加倉 <b>{_dz_n(pos['next_add'])}</b>（加 {pos['next_add_lots']} 張）" if pos.get("next_add") else "　已加滿") + f"""
          　現在止蝕會虧 <span class='neg'>{_dz_n(pos['loss_if_sl_now'], '{:,.0f}')} 點</span></div></div>"""
    years = "、".join(f"{y} {v:+,}" for y, v in bt["by_year"].items())
    wr = st.get("win_rate")
    fwd = f"""
      <div class='grid' style='margin-bottom:10px'>
        <div class='card'><div class='card-title'>前向：已平倉</div><div class='card-value'>{st['trades']}</div>
             <div class='card-desc'>止蝕 {st['n_sl']} 次</div></div>
        <div class='card'><div class='card-title'>勝率</div><div class='card-value'>{_dz_n(wr * 100 if wr is not None else None, '{:.1f}%')}</div></div>
        <div class='card'><div class='card-title'>RRR（實際／最壞）</div><div class='card-small'>{_dz_n(st['rrr'], '{:.2f}')}／{_dz_n(st['worst_rrr'], '{:.4f}')}</div>
             <div class='card-desc'>平均贏 {_dz_n(st['avg_win'], '{:.0f}')}・平均輸 {_dz_n(st['avg_loss'], '{:.0f}')}</div></div>
        <div class='card'><div class='card-title'>總盈虧</div><div class='card-value {pnl_class(st['total_pts'])}'>{st['total_pts']:+,.0f} 點</div>
             <div class='card-desc'>HK${st['total_hkd']:+,}・回撤 {st['max_dd_pts']:,.0f}</div></div>
      </div>"""
    fill_zh = {"open": "入場", "add": "加倉", "tp": "止賺", "sl": "止蝕"}
    rows = ""
    for t in (data.get("trades", {}).get(k) or [])[:30]:
        fills = "、".join(f"{f['time'][5:16]} {fill_zh.get(f['kind'], f['kind'])} {f['price']:,.0f}" for f in t.get("fills", []))
        rows += (f"<tr><td>{esc(t['entry_tk'][5:16])}</td><td>{esc(t['side'])}</td><td>{t['lots']}</td>"
                 f"<td>{esc(fill_zh.get(t['reason'], t['reason']))} {t['exit']:,.0f}</td>"
                 f"<td class='{pnl_class(t['pnl'])}'>{t['pnl']:+,.0f}</td><td class='muted' style='font-size:12px'>{esc(fills)}</td></tr>")
    trades_html = (f"<div class='scroll'><table><tr><th>入場</th><th>方向</th><th>最多張</th><th>出場</th><th>點</th><th>過程</th></tr>{rows}</table></div>"
                   if rows else "<p class='muted'>前向測試還沒有已平倉的交易。</p>")
    return f"""
    <div class='section' style='border-top:5px solid {color}'>
      <h2>{esc(p['name'])}　<span class='muted' style='font-size:13px'>{'60 分 K ' if p.get('tf') == 60 else ''}RSI {'轉向' if p['trig'] == 'confirm' else '穿越'}・升跌 ≥ 2%・間距 {p['g_atr']} × ATR20・
          1→2→4 張・止賺 {p['tp']:.0f}・止蝕 {p['sl']:,.0f}{'・過去 5 日同向 ≥ 3% 不做' if p.get('run5') else ''}{'・Nasdaq 同向不做' if p.get('nq') else ''}・留倉</span></h2>
      <h3 style='font-size:15px'>📅 今日策略</h3>{today_html}
      {_dz_option_html(k, data)}
      <h3 style='font-size:15px; margin-top:18px'>📒 前向測試（{esc(data.get('start') or '未開始')} 起）</h3>{fwd}{trades_html}
      <h3 style='font-size:15px; margin-top:18px'>🧪 八年回測（過度擬合的參數）</h3>
      <table>
        <tr><th style='width:150px'>筆數／勝率</th><td>{bt['n']} 筆／{bt['win']:.0%}（止蝕 {bt['n_sl']} 次；加滿 4 張 {bt['full_adds']} 次）</td></tr>
        <tr><th>每筆（前五年／後三年）</th><td>+{bt['exp_train']}／+{bt['exp_test']} 點；八年 +{bt['total']:,} 點（約 HK${bt['total'] * DIZAI_POINT_HKD:,}）</td></tr>
        <tr><th>RRR</th><td>實際：八年沒有輸過，算不出；最壞 {bt['worst_rrr']}（平均贏 {bt['avg_win']} ÷ 4 張止蝕 {p['sl'] * max_lots:,.0f}）
            → 一次止蝕要贏約 {p['sl'] * max_lots / bt['avg_win']:.0f} 筆才補回</td></tr>
        <tr><th>安全邊際</th><td>最遠逆向 {bt['max_mae']:,} 點，離止蝕只差 <b class='neg'>{p['sl'] - bt['max_mae']:,.0f} 點</b>；最長持倉 {bt['max_days']} 個交易日</td></tr>
        <tr><th>Sharpe／最大回撤</th><td>{bt.get('sharpe', '—')}（前五年 {bt.get('sharpe_train', '—')}／後三年 {bt.get('sharpe_test', '—')}）；
            連浮虧最大回撤（收市計）−HK${-bt.get('mdd_hkd', 0):,}；年化 HK${bt.get('ann_hkd', 0):,}</td></tr>
        <tr><th>逐年</th><td style='font-size:12px'>{esc(years)}</td></tr>
      </table>
    </div>"""


def build_dizai_page(data):
    nav = page_nav("dizai")
    head = (f"<div class='nav'><div class='brand'><h1 class='page-title'>⛰️ 地載陣・恒指升跌 2% 逆市加倍攤平</h1></div>{nav}</div>"
            "<p class='muted'>八陣之「地載」：大地承載萬物。恒指即月期貨當日升或跌 2% 以上、1 分 K RSI 出現訊號就逆市入場；"
            "逆向再走就加倍承托（1→2→4 張），價格回到平均成本附近就全部平倉；留倉直到止賺或止蝕。"
            "幾組同時做紙上前向測試：穩、進、穩60，以及加上 Nasdaq 跨市場篩選（美股同方向走就不逆市）的兩組；"
            "最上方的「地載・合」把幾個互不相關的成份合成一個組合（分含／不含地載・衡兩個版本）；「地載・衡」每年用前兩年數據重選參數、設 2% 災難止蝕。"
            f"數據：富途恒指即月期貨 1 分 K，每 5 分鐘更新。最新 {esc((data.get('mark') or {}).get('time', '—')[5:16])}"
            f"（香港）・RSI(14) {_dz_n(data.get('rsi'), '{:.1f}')}</p>")
    warn = ("<div class='section' style='border-left:5px solid #dc3545'><b>⚠️ 先讀這段（以下四組）</b><ul style='margin:8px 0 0 18px; font-size:13px'>"
            "<li>兩組參數都是用 2018–2026 八年數據<b>刻意挑出來的（curve fitting）</b>，八年零止蝕不代表將來不會止蝕。</li>"
            "<li>這是「贏小錢、偶爾輸大錢」的策略：勝率接近 100%，但一次止蝕（4 張）約 −4,000 點（穩）、−12,000 點（進）、"
            "−6,000 點（進＋Nasdaq，止蝕 1,500）。八年之中穩、進曾經只差 21 點／306 點就觸發；加 Nasdaq 篩選後最遠逆向 564／986 點。</li>"
            "<li>留倉可長達幾星期，會跨越轉月；實際操作要轉倉，並預留 4 張恒指的保證金與承受浮虧的資金。</li>"
            "<li>這是研究用的紙上交易，不是真實下單，也不構成任何投資建議。期貨有槓桿，可能損失多於本金。</li></ul></div>")
    if data.get("status") != "ok":
        head += "<div class='section'>前向測試還沒有數據：等本地推送腳本 v14 開始推 1 分 K（每 5 分鐘一次）。</div>"
    heng = ((_dz_he_html(data["he"]) if data.get("he") else "") + (_dz_heng_html(data["heng"]) if data.get("heng") else "")
            + (_dz_que_html(data["que"]) if data.get("que") else "") + (_dz_tupo_html(data["tupo"]) if data.get("tupo") else ""))
    body = head + print_toolbar_html("⛰️ 地載陣・恒指升跌 2% 逆市加倍攤平") + heng + warn + "".join(_dz_variant_html(k, data) for k in DIZAI_VARIANTS) + \
        "<p class='muted' style='font-size:12px'>JSON：<a href='?view=dizai&amp;format=json'>?view=dizai&amp;format=json</a>・" \
        "規則與回測：research/hsi_futures_range/RSI_AVG_DOWN_REPORT.md</p>"
    # [R157] 唔用 meta refresh（列印視窗開住時會重載）；列印中就唔重載
    return html_page("地載陣・恒指逆市加倍攤平", body, head_extra=PRINT_CSS + "<script>setTimeout(function r(){if(window.__printing){setTimeout(r,60000)}else{location.reload()}},60000)</script>")


def handle_dizai_get(req):
    try:
        data = dizai_data()
    except StorageError as exc:
        print(f"⚠️ [地載陣讀取失敗] {exc}", flush=True)
        if req.args.get("format") == "json":
            return _json_response({"status": "error", "message": "storage read failed"}, 503)
        return html_page("地載陣", "<div class='section'>讀取失敗，請稍後再試。</div>")
    if req.args.get("format") == "json":
        return _json_response(data)
    return build_dizai_page(data)


# ======== [R144] 🧭 策略總表 ========
def _sp(side, lots=1, detail="", since=None):
    return {"side": side, "lots": lots, "detail": detail, "since": since}


# =============================================================================
# [R159] ☁️ 雲垂陣頁（?view=yunchui；&format=json）：雲垂陣工作階段維護公開 JSON，本頁讀取＋疊上富途即時 Δ。
# 唔顯示權益、保證金、帳戶資料。只係資訊，唔落單。
# =============================================================================
YUNCHUI_URL = os.environ.get(
    "YUNCHUI_PUBLIC_URL",
    "https://raw.githubusercontent.com/ai93560137/20260918/claude/dazzling-curie-f3xzb8/tradingview/data_external/yunchui_public.json")
YUNCHUI_GCS = "yunchui/public.json"                                       # GitHub 抓不到時的後備
YUNCHUI_CACHE_SEC = 120
_yunchui_cache = {"ts": 0.0, "data": None}


def yunchui_public_json():
    """GitHub raw → 記憶體快取 → GCS 後備（同八陣圖 levels.json 做法）。回傳 (dict, 來源文字) 或 None。"""
    now = now_ts()
    cached = _yunchui_cache["data"]
    if cached is not None and now - _yunchui_cache["ts"] < YUNCHUI_CACHE_SEC:
        return cached
    result = None
    try:
        response = requests.get(YUNCHUI_URL, timeout=8, headers={"Cache-Control": "no-cache"})
        if response.ok:
            body = response.json()
            if isinstance(body, dict) and isinstance(body.get("strategy"), dict) and isinstance(body.get("positions"), list):
                result = (body, "github")
                try:
                    gcs_write_text(YUNCHUI_GCS, json.dumps(body, ensure_ascii=False))
                except Exception as exc:                                  # 後備寫不進去不影響顯示
                    print(f"⚠️ [雲垂陣 後備寫入失敗] {exc}", flush=True)
    except Exception as exc:
        print(f"⚠️ [雲垂陣 公開 JSON 抓取失敗] {exc}", flush=True)
    if result is None:
        try:
            fallback = gcs_read_json(YUNCHUI_GCS, None)
        except Exception:
            fallback = None
        if isinstance(fallback, dict) and isinstance(fallback.get("strategy"), dict):
            result = (fallback, "gcs 後備（GitHub 暫時抓不到）")
    if result is not None:
        _yunchui_cache.update(ts=now, data=result)
    return result


def yunchui_data():
    """公開 JSON＋富途即時 Δ／止損用量／對沖手數（有就用即時，冇先退回 JSON）。"""
    pub = yunchui_public_json()
    if pub is None:
        return {"status": "error", "message": "雲垂陣公開數據抓不到，也沒有後備副本"}
    body, served = pub
    status = body.get("status") if isinstance(body.get("status"), dict) else {}
    hsi = status.get("hsi") if isinstance(status.get("hsi"), dict) else {}
    mes = status.get("mes") if isinstance(status.get("mes"), dict) else {}
    try:
        fr = futu_real_view()
    except Exception as exc:
        print(f"⚠️ [雲垂陣 即時數據讀取失敗] {exc}", flush=True)
        fr = None
    team = next((t for t in (fr or {}).get("teams") or [] if t.get("team") == "雲垂陣"), None) or {}
    live = team.get("delta") if isinstance(team.get("delta"), dict) else None
    band = (live or {}).get("band") or to_float(hsi.get("band")) or 0.5
    if live:
        net, straddle, hedge, hsi_all = live["net"], live.get("straddle"), live.get("hedge"), live.get("hsi_all")
        when = (fr or {}).get("run_hkt")
    else:
        net, straddle, hsi_all = to_float(hsi.get("net_delta")), to_float(hsi.get("straddle_delta")), None
        hedge = to_float(hsi.get("hedge_lots"))                          # 1 手 MHI 期貨＝Δ 1 手
        when = hsi.get("hedge_verified_hkt") or body.get("updated_hkt")
    delta = {"source": "live" if live else "json", "time_hkt": when, "band": band, "net": net, "straddle": straddle, "hedge": hedge,
             "hsi_all": hsi_all, "room_up": None if net is None else band - net, "room_down": None if net is None else net + band,
             "stale": bool(live and (fr or {}).get("stale")), "weekend": bool(live and (fr or {}).get("weekend")),
             "age_min": (fr or {}).get("age_min") if live else None,
             "mes_straddle": to_float(mes.get("straddle_delta")), "mes_es": to_float(mes.get("es")), "hsi_front": to_float(hsi.get("front"))}
    live_hedge_lots = next((r["qty"] for r in team.get("rows") or [] if str(r.get("use", "")).startswith("MHI 期貨 Δ 對沖")), None)
    stops = {x["name"]: x["use"] for x in team.get("stops") or []}
    return {"status": "ok", "served_from": served, "updated_hkt": body.get("updated_hkt"), "strategy": body.get("strategy"),
            "positions": body.get("positions"), "events": body.get("events") or [], "corrections": body.get("corrections") or [],
            "delta": delta, "hedge_lots_live": live_hedge_lots, "stop_use": stops, "live_run_hkt": (fr or {}).get("run_hkt")}


def _yc_bar(d):
    """含對沖淨 Δ 對 ±界線嘅橫條：中間係 0，標記係現時淨 Δ。"""
    net, band = d.get("net"), d.get("band") or 0.5
    if net is None:
        return "<p class='muted'>暫時冇淨 Δ 數字。</p>"
    pct = max(0.0, min(100.0, (net + band) / (2 * band) * 100))
    use = abs(net) / band
    color = "#dc3545" if use > 1 else ("#d97706" if use >= 0.8 else "#198754")
    up, down = d["room_up"], d["room_down"]
    return (f"<div style='position:relative; height:16px; background:#eef1f4; border-radius:8px; margin:10px 0 4px'>"
            f"<div style='position:absolute; left:50%; top:-3px; bottom:-3px; width:2px; background:#6c757d'></div>"
            f"<div style='position:absolute; left:calc({pct:.1f}% - 7px); top:1px; width:14px; height:14px; border-radius:50%; background:{color}'></div></div>"
            f"<div style='display:flex; justify-content:space-between; font-size:11px; color:#6c757d'><span>−{band:g}</span><span>0</span><span>+{band:g}</span></div>"
            f"<div style='font-size:13px; margin-top:6px'>預算：Δ 再加最多 <b>{max(up, 0):.2f}</b> 手、再減最多 <b>{max(down, 0):.2f}</b> 手"
            + ("　<b class='neg'>⚠ 已超出界線</b>" if use > 1 else "") + "</div>")


def _yc_num(v, nd=2, sign=False):
    return "—" if not isinstance(v, (int, float)) else (f"{v:+,.{nd}f}" if sign else f"{v:,.{nd}f}")


def build_yunchui_page(data):
    nav = page_nav("yunchui")
    head = (f"<div class='nav'><div class='brand'><h1 class='page-title'>☁️ 雲垂陣・賣跨式＋期貨 Δ 對沖</h1></div>{nav}</div>")
    if data.get("status") != "ok":
        return html_page("雲垂陣", head + f"<div class='section'>{esc(data.get('message') or '暫時讀取失敗，請稍後再試。')}</div>")
    st = data["strategy"] if isinstance(data.get("strategy"), dict) else {}
    d = data["delta"]
    rules = "".join(f"<li>{esc(str(x))}</li>" for x in (st.get("rules") or []))
    intro = (f"<div class='section'><h2>{esc(str(st.get('icon') or '☁️'))} {esc(str(st.get('name') or '雲垂陣'))}</h2>"
             f"<p>{esc(str(st.get('summary') or ''))}</p><b>規則</b><ul style='margin:6px 0 0 18px; font-size:13px; line-height:1.7'>{rules}</ul></div>")
    # Δ 預算
    if d["source"] == "live":
        note = (f"即時（富途持倉）：{esc(str(d.get('time_hkt') or '—'))} HKT"
                + (f"（{d['age_min']} 分鐘前）" if d.get("age_min") is not None else "")
                + ("　<span class='neg'>⚠ 數據已過期</span>" if d.get("stale") else "")
                + ("　週末休市，星期一 06:00 起恢復更新" if d.get("weekend") else ""))
    else:
        note = f"<span class='neg'>非即時</span>：沿用日報時點 {esc(str(d.get('time_hkt') or '—'))} HKT（富途即時數據暫時冇）"
    cls = "neg" if d.get("net") is not None and abs(d["net"]) > d["band"] else ""
    delta_html = (
        f"<div class='section'><h2>📐 Δ 預算（單位：MHI 手）</h2><p class='muted' style='font-size:12px'>{note}</p>"
        "<div class='grid'>"
        f"<div class='card'><div class='card-title'>月跨式 Δ（唔含對沖）</div><div class='card-value'>{_yc_num(d.get('straddle'), 2, True)}</div></div>"
        f"<div class='card'><div class='card-title'>MHI 期貨對沖 Δ</div><div class='card-value'>{_yc_num(d.get('hedge'), 2, True)}</div></div>"
        f"<div class='card'><div class='card-title'>含對沖淨 Δ（界線 ±{d['band']:g}）</div><div class='card-value {cls}'>{_yc_num(d.get('net'), 2, True)}</div></div>"
        f"<div class='card'><div class='card-title'>MES 跨式 Δ（日報）</div><div class='card-value'>{_yc_num(d.get('mes_straddle'), 2, True)}</div>"
        f"<div class='card-desc'>標普 {_yc_num(d.get('mes_es'), 0)}・日報時點 {esc(str(data.get('updated_hkt') or '—'))} HKT</div></div>"
        "</div>" + _yc_bar(d)
        + ("<p class='muted' style='font-size:12px'>恒指全部淨 Δ " + _yc_num(d['hsi_all'], 2, True)
           + " 手 MHI（連風揚陣週權、蛇蟠陣人手倉）；唔屬雲垂對沖規則。</p>" if d.get("hsi_all") is not None else "")
        + "</div>")
    # 持倉卡
    cards = ""
    for p in data["positions"]:
        if not isinstance(p, dict):
            continue
        pid = str(p.get("id") or "")
        rows = []
        add = lambda k, v: rows.append(f"<tr><th style='width:42%'>{esc(k)}</th><td>{v}</td></tr>")
        add("合約", esc(str(p.get("instrument") or "—")))
        if p.get("net_lots") is not None:                               # 期貨對沖
            lots = data.get("hedge_lots_live")
            add("淨手數", (f"<b class='{'neg' if lots < 0 else 'pos'}'>{lots:+g}</b>（富途即時）" if isinstance(lots, (int, float))
                          else f"{p.get('net_lots'):+g}（記錄）"))
            add("開倉價", _yc_num(to_float(p.get("open_price")), 0))
            add("開倉時間", esc(str(p.get("opened_hkt") or "—")) + " HKT")
        else:
            add("行使價", _yc_num(to_float(p.get("strike")), 0))
            add("到期日", esc(str(p.get("expiry") or "—")))
            add("張數", "沽 " + esc(str(p.get("qty") or "—")) + "（Call＋Put）")
            cred = f"{_yc_num(to_float(p.get('credit_pts')), 1)} 點" if p.get("credit_pts") is not None else "—"
            cred += (f"（HK${p['credit_hkd']:,.0f}）" if isinstance(p.get("credit_hkd"), (int, float)) else
                     f"（US${p['credit_usd']:,.1f}）" if isinstance(p.get("credit_usd"), (int, float)) else "")
            add("收取權利金", cred)
            add("止損線", f"跨式買回總價 ≥ <b>{_yc_num(to_float(p.get('stop_buyback_pts')), 1)} 點</b>（權利金 2 倍）")
            use = data["stop_use"].get(pid)
            if use is not None:
                add("止損用量", f"<b>{use * 100:.0f}%</b>（富途即時）")
            add("建倉日", esc(str(p.get("entry_date") or "—")))
            iv = p.get("entry_atm_iv") if p.get("entry_atm_iv") is not None else p.get("entry_iv")
            if iv is not None:
                add("入場 IV", f"{_yc_num(to_float(iv), 2)}%")
        cards += f"<div class='card'><div class='card-title' style='font-size:15px'>{esc(pid)}</div><table style='width:100%'>{''.join(rows)}</table></div>"
    pos_html = f"<div class='section'><h2>📌 持倉</h2><div class='grid' style='grid-template-columns:repeat(auto-fit,minmax(280px,1fr))'>{cards}</div></div>"
    # 事件、更正
    ev = "".join(f"<li style='margin:6px 0'><b>{esc(str(e.get('date') or ''))}</b>　{esc(str(e.get('text') or ''))}</li>"
                 for e in data["events"] if isinstance(e, dict))
    events_html = (f"<div class='section'><h2>🕒 事件時間線</h2><ul style='margin:0 0 0 18px; font-size:13px; line-height:1.6'>{ev}</ul></div>"
                   if ev else "")
    corr = "".join(f"<div style='margin:8px 0; white-space:pre-wrap; font-size:13px; line-height:1.7'><b>{esc(str(c.get('date') or ''))}</b>　{esc(str(c.get('text') or ''))}</div>"
                   for c in data["corrections"] if isinstance(c, dict))
    corr_html = (f"<div class='section' style='border-left:5px solid #dc3545'><h2>📝 更正紀錄</h2>{corr}</div>" if corr else "")
    foot = (f"<p class='muted' style='font-size:12px'>{esc(str(st.get('disclaimer') or '只作資訊展示，唔係投資建議。'))}"
            f"　公開數據更新 {esc(str(data.get('updated_hkt') or '—'))} HKT（來源：{esc(str(data.get('served_from') or ''))}）・"
            "JSON：<a href='?view=yunchui&amp;format=json'>?view=yunchui&amp;format=json</a></p>")
    body = (head + print_toolbar_html("☁️ 雲垂陣・賣跨式＋期貨 Δ 對沖") + intro + delta_html + pos_html + events_html + corr_html + foot)
    return html_page("雲垂陣", body, head_extra=PRINT_CSS + "<script>setTimeout(function r(){if(window.__printing){setTimeout(r,120000)}else{location.reload()}},120000)</script>")


def handle_yunchui_get(req):
    try:
        data = yunchui_data()
    except Exception as exc:
        log_event(f"⚠️ [雲垂陣頁失敗] {exc}", severity="WARNING", component="yunchui")
        data = {"status": "error", "message": "讀取失敗，請稍後再試。"}
    if req.args.get("format") == "json":
        return _json_response(data, 200 if data.get("status") == "ok" else 503)
    return build_yunchui_page(data)


# =============================================================================
# [R160] 🐤 金絲雀頁（?view=canary；&format=json）：只顯示金絲雀工作流產出嘅數字（唔重算燈色），唔影響下單、唔入電閘。
# 數據：預設分支 canary/ 底下 tg_daily.txt、canary_daily.csv、sent_log.csv、daily_log.csv（GitHub 工作流每日 HKT 06:30 更新）。
# 記憶體快取 30 分鐘；讀唔到就顯示上次成功版本同讀取時間（GCS canary/ 後備）。
# =============================================================================
CANARY_RAW_BASE = os.environ.get(
    "CANARY_RAW_BASE", "https://raw.githubusercontent.com/ai93560137/20260918/claude/gcp-trading-v12-rewrite-bz75t2/canary").rstrip("/")
CANARY_FILES = ("tg_daily.txt", "canary_daily.csv", "sent_log.csv", "daily_log.csv", "watch_status.json")   # [R365] 加 👀 留神清單（W2）
CANARY_CACHE_SEC = 1800
CANARY_KEEP_ROWS = 40                                       # 後備只存 canary_daily.csv 最後幾列
_canary_cache = {"ts": 0.0, "data": None}
CANARY_WD = "一二三四五六日"
CANARY_FOOTER = "這是市場風險的天氣預報，不是買賣建議。金絲雀預測震盪，不預測漲跌。"
LIGHT_ICON = {"綠": "🟢", "紅": "🔴", "深紅": "🔴", "黃": "🟡", "走平": "⚪", "灰": "⚪"}


def canary_date(text):
    """YYYY-MM-DD → MM-DD(星期)；格式唔啱就原樣。"""
    try:
        d = datetime.strptime(str(text)[:10], "%Y-%m-%d")
        return f"{d:%m-%d}({CANARY_WD[d.weekday()]})"
    except ValueError:
        return str(text or "—")


def canary_hkt(utc_text):
    """2026-10-11T22:38Z → 10-12(一) 06:38 HKT。"""
    try:
        t = datetime.strptime(str(utc_text)[:16], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc).astimezone(HK_TZ)
        return f"{canary_date(t.strftime('%Y-%m-%d'))} {t:%H:%M} HKT"
    except ValueError:
        return str(utc_text or "—")


def _canary_parse_csv(text):
    return list(csv.DictReader(io.StringIO(text or "")))


def canary_fetch():
    """四個檔案：GitHub raw → 記憶體快取（30 分鐘）→ GCS 後備。回傳 {files, fetched_utc, stale_files}；全冇就 None。"""
    now = now_ts()
    cached = _canary_cache["data"]
    if cached is not None and now - _canary_cache["ts"] < CANARY_CACHE_SEC:
        return cached
    files, stale, ok_any = {}, [], False
    prev = cached["files"] if cached else {}
    for name in CANARY_FILES:
        text = None
        try:
            r = requests.get(f"{CANARY_RAW_BASE}/{name}", timeout=10, headers={"Cache-Control": "no-cache"})
            if r.ok and r.text.strip():
                text = r.text
                ok_any = True
                try:
                    keep = text
                    if name == "canary_daily.csv":
                        lines = text.splitlines()
                        keep = "\n".join(lines[:1] + lines[-CANARY_KEEP_ROWS:])
                    gcs_write_text(f"canary/{name}", keep)
                except Exception as exc:                          # 後備寫唔入唔影響顯示
                    print(f"⚠️ [金絲雀 後備寫入失敗] {name} {exc}", flush=True)
        except Exception as exc:
            print(f"⚠️ [金絲雀 抓取失敗] {name} {exc}", flush=True)
        if text is None:
            text = prev.get(name)                                  # 上次成功版本
            if text is None:
                try:
                    fb = gcs_read_text(f"canary/{name}")
                except Exception:
                    fb = None
                text = fb if isinstance(fb, str) and fb.strip() else None
            if text is not None:
                stale.append(name)
        if text is not None:
            files[name] = text
    if not files:
        return None
    fetched = (cached or {}).get("fetched_utc") if (stale and cached and not ok_any) else fmt_utc()
    data = {"files": files, "fetched_utc": fetched, "stale_files": stale}
    if ok_any or cached is None:
        _canary_cache.update(ts=now, data=data)
    return data


def _cf(v):
    try:
        return float(v) if str(v).strip() != "" else None
    except ValueError:
        return None


def _canary_blocks(tg):
    """tg_daily.txt 以空行分段；回傳 [(首行, 全文)]。"""
    return [(b.split("\n", 1)[0], b) for b in re.split(r"\n\s*\n", tg or "") if b.strip()]


def canary_data(now=None):
    pack = canary_fetch()
    if pack is None:
        return {"status": "error", "message": "金絲雀數據讀不到，也沒有上次成功的版本。"}
    f = pack["files"]
    daily = _canary_parse_csv(f.get("canary_daily.csv"))
    sent = _canary_parse_csv(f.get("sent_log.csv"))
    dlog = _canary_parse_csv(f.get("daily_log.csv"))
    tg = f.get("tg_daily.txt") or ""
    if not daily or not sent:
        return {"status": "error", "message": "金絲雀數據格式不完整，請稍後再試。"}
    last_sent, last = sent[-1], daily[-1]
    D = last_sent.get("light_date") or last.get("date")
    drow = next((r for r in reversed(daily) if r.get("date") == D), last)
    didx = daily.index(drow)
    prev = daily[didx - 1] if didx > 0 else None

    def latest_val(col):
        for r in reversed(daily[:didx + 1]):
            if r.get(col, "").strip() != "":
                return r
        return None

    def axis(name, a, b, slope, light_col, streak_col, label, minus_desc):
        va, vb, sv = _cf(drow.get(a)), _cf(drow.get(b)), _cf(drow.get(slope))
        pv = _cf(prev.get(slope)) if prev else None
        return {"key": name, "label": label, "light": drow.get(light_col) or "—", "date": drow.get("date"), "a": va, "b": vb,
                "diff": sv, "a_name": a.upper(), "b_name": b.upper(), "streak_days": last_sent.get(streak_col),
                "prev_date": prev.get("date") if prev else None, "prev_diff": pv, "desc": minus_desc}

    axes = [axis("short", "vix9d", "vix", "slope_9d", "axis_short", "streak_short", "短期軸（一週 vs 一月保險）", "VIX9D − VIX，>0 紅"),
            axis("disaster", "vix", "vix3m", "slope_3m", "axis_disaster", "streak_disaster", "災難軸（一月 vs 三月保險）", "VIX − VIX3M，>0 深紅")]
    birds = []
    for name, col, p90, flag, asia in (("VVIX", "vvix", "vvix_p90", "yellow_vvix", False), ("MOVE", "move", "move_p90", "yellow_move", False),
                                       ("AXVI", "axvi", "axvi_p90", "yellow_axvi", True), ("VHSI（試用）", "vhsi", "vhsi_p90", "trial_yellow_vhsi", True)):
        v, p = _cf(drow.get(col)), _cf(drow.get(p90))
        entry = {"name": name, "asia": asia, "value_date": drow.get("date") if v is not None else None, "value": v, "p90": p,
                 "gap_pct": (v / p - 1) * 100 if v is not None and p else None, "lit": drow.get(flag) == "1" if v is not None else None,
                 "counted": v is not None, "trial": "試用" in name}
        if v is None:
            lr = latest_val(col)
            if lr:
                entry.update(last_date=lr.get("date"), last_value=_cf(lr.get(col)), last_p90=_cf(lr.get(p90)))
        birds.append(entry)
    trial = [{"name": n, "lit": drow.get(c) == "1" if drow.get(c, "").strip() != "" else None}
             for n, c in (("黃×2（三隻黃鳥亮數 ≥ 2）", "trial_yellow2"), ("深黃 VVIX p95", "trial_deep_yellow"), ("紅相對深度 p90", "trial_red_deep"),
                          ("9D 對 3M 倒掛", "trial_red_9d3m"), ("黃 VHSI p90", "trial_yellow_vhsi"))]
    w1 = next((r for r in reversed(dlog) if r.get("date") == D), dlog[-1] if dlog else {})
    w1_info = {"lit": w1.get("w1_fear_spike") == "1" if w1 else None, "ratio": _cf(w1.get("vvix_vix_ratio")), "p10": _cf(w1.get("ratio_p10"))}
    try:                                                                # [R365] 👀 留神清單（觀察名單 W2，無警報權）
        watch = json.loads(f.get("watch_status.json") or "null")
    except ValueError:
        watch = None
    if not isinstance(watch, dict) or not isinstance(watch.get("rules"), list):
        watch = None
    blocks = _canary_blocks(tg)
    cite = [b for first, b in blocks if first.startswith("🔁") or first.startswith("📐")]
    rows30 = []
    for r in reversed(daily[-30:]):
        rows30.append({"date": r.get("date"), "slope_9d": _cf(r.get("slope_9d")), "slope_3m": _cf(r.get("slope_3m")),
                       "vvix_over_p90": (_cf(r.get("vvix")), _cf(r.get("vvix_p90"))), "move_over_p90": (_cf(r.get("move")), _cf(r.get("move_p90"))),
                       "axvi_over_p90": (_cf(r.get("axvi")), _cf(r.get("axvi_p90"))), "axis_short": r.get("axis_short"),
                       "axis_disaster": r.get("axis_disaster"), "yellow": r.get("yellow")})
    t = (now or datetime.now(HK_TZ)).astimezone(HK_TZ)
    today = t.strftime("%Y-%m-%d")
    outdated = (t.hour, t.minute) >= (7, 30) and last_sent.get("report_date") != today
    top = {"report_date": last_sent.get("report_date"), "light_date": D, "apply_date": last_sent.get("apply_date_pred"),
           "generated_hkt": canary_hkt(last_sent.get("generated_at_utc")), "light_note": "此燈色用於燈色日之後嘅交易日（lag=1）",
           "outdated": outdated, "today_hkt": today}
    return {"status": "ok", "top": top, "axes": axes, "birds": birds, "trial": trial, "w1": w1_info, "watch": watch, "rows30": rows30,
            "cite": cite, "sent_log": list(reversed(sent[-10:])), "tg_daily": tg, "fetched_utc": pack["fetched_utc"],
            "stale_files": pack["stale_files"], "yellow": {"light": drow.get("light") or drow.get("yellow"), "count": drow.get("yellow_count"),
                                                            "streak": last_sent.get("streak_yellow")}}


def canary_json(data):
    if data.get("status") != "ok":
        return data
    return {k: data[k] for k in ("status", "top", "axes", "birds", "yellow", "watch", "rows30", "fetched_utc", "stale_files")}


def _cn(v, nd=2, sign=False):
    return "—" if not isinstance(v, (int, float)) else (f"{v:+,.{nd}f}" if sign else f"{v:,.{nd}f}")


def build_canary_page(data):
    nav = page_nav("canary")
    head = f"<div class='nav'><div class='brand'><h1 class='page-title'>🐤 金絲雀・市場風險天氣預報</h1></div>{nav}</div>"
    if data.get("status") != "ok":
        return html_page("金絲雀", head + f"<div class='section'>{esc(data.get('message') or '暫時讀取失敗，請稍後再試。')}</div>")
    top = data["top"]
    warn = ""
    if top["outdated"]:
        warn += ("<div class='section' style='border-left:5px solid #d97706; background:#fff8e1'><b style='color:#b45309'>"
                 f"⚠ 今日金絲雀未更新</b>：最後一份報告日 {esc(canary_date(top['report_date']))}，今日係 {esc(canary_date(top['today_hkt']))}（過咗香港 07:30）。</div>")
    if data["stale_files"]:
        warn += ("<div class='section' style='border-left:5px solid #dc3545'>⚠ 暫時讀唔到最新檔案（"
                 f"{esc('、'.join(data['stale_files']))}），顯示上次成功版本；讀取時間 {esc(canary_hkt(data['fetched_utc']))}。</div>")
    cards = ("<div class='grid'>"
             f"<div class='card'><div class='card-title'>報告日（香港）</div><div class='card-value'>{esc(canary_date(top['report_date']))}</div>"
             f"<div class='card-desc'>發出 {esc(top['generated_hkt'])}</div></div>"
             f"<div class='card'><div class='card-title'>燈色日 D</div><div class='card-value'>{esc(canary_date(top['light_date']))}</div></div>"
             f"<div class='card'><div class='card-title'>適用日</div><div class='card-value'>{esc(canary_date(top['apply_date']))}</div></div>"
             f"<div class='card'><div class='card-title'>黃燈（側翼鳥）</div><div class='card-value'>{LIGHT_ICON.get(data['yellow']['light'] or '', '')} {esc(str(data['yellow']['light'] or '—'))}</div>"
             f"<div class='card-desc'>亮 {esc(str(data['yellow']['count'] or '—'))} 隻・連續 {esc(str(data['yellow']['streak'] or '—'))} 日</div></div></div>"
             f"<p class='muted' style='font-size:13px'>⏰ 此燈色用於燈色日 D（{esc(canary_date(top['light_date']))}）之後嘅交易日（lag=1），第一個適用日 {esc(canary_date(top['apply_date']))}。"
             "只顯示金絲雀工作流產出嘅數字，唔重算燈色；唔影響下單、唔入電閘。</p>")
    ax = ""
    for a in data["axes"]:
        chg = ""
        if a["prev_date"] and a["prev_diff"] is not None:
            chg = f"；變化：{esc(canary_date(a['prev_date']))} {_cn(a['prev_diff'], 2, True)} → {esc(canary_date(a['date']))} {_cn(a['diff'], 2, True)}"
        ax += (f"<div class='card'><div class='card-title'>{esc(a['label'])}</div>"
               f"<div class='card-value'>{LIGHT_ICON.get(a['light'], '')} {esc(a['light'])}</div>"
               f"<div class='card-desc' style='color:#495057'>連續 {esc(str(a['streak_days'] or '—'))} 日<br>"
               f"{esc(canary_date(a['date']))}：{esc(a['a_name'])} {_cn(a['a'])} − 同日 {esc(a['b_name'])} {_cn(a['b'])} = <b>{_cn(a['diff'], 2, True)}</b>"
               f"（{esc(a['desc'])}）{chg}</div></div>")
    axes_html = f"<div class='section'><h2>🚦 三軸（燈色日 {esc(canary_date(top['light_date']))}）</h2><div class='grid' style='grid-template-columns:repeat(auto-fit,minmax(320px,1fr))'>{ax}</div></div>"
    brs = ""
    for b in data["birds"]:
        if b["counted"]:
            state = "亮" if b["lit"] else "滅"
            gap = f"{b['gap_pct']:+.1f}%" if b["gap_pct"] is not None else "—"
            brs += (f"<tr><td>{esc(b['name'])}</td><td>{esc(canary_date(b['value_date']))}</td><td>{_cn(b['value'])}</td><td>{_cn(b['p90'])}</td>"
                    f"<td>{gap}</td><td>{'🟡' if b['lit'] else '⚪'} {state}</td></tr>")
        else:
            last = (f"；最近值 {esc(canary_date(b.get('last_date')))} {_cn(b.get('last_value'))}（p90 {_cn(b.get('last_p90'))}）"
                    if b.get("last_date") else "")
            brs += (f"<tr><td>{esc(b['name'])}</td><td colspan='5'><b>{esc(canary_date(top['light_date']))} 列冇值，不計入 D 燈色</b>{last}</td></tr>")
    birds_html = ("<div class='section'><h2>🐦 黃鳥（各鳥值 vs 自身 252 交易日 p90）</h2><div class='scroll'><table>"
                  "<tr><th>鳥</th><th>值日</th><th>值</th><th>p90</th><th>距門檻</th><th>狀態</th></tr>" + brs + "</table></div>"
                  "<p class='muted' style='font-size:12px'>亞洲鳥（AXVI、VHSI）D 列冇值就唔計入 D 燈色；VHSI 係試用層。</p></div>")
    tr = "".join(f"<tr><td>{esc(t['name'])}</td><td>{'—' if t['lit'] is None else ('亮' if t['lit'] else '滅')}</td></tr>" for t in data["trial"])
    w1 = data["w1"]
    tr += (f"<tr><td>W1 VVIX/VIX &lt; p10（恐慌尖峰觀察）</td><td>{'—' if w1['lit'] is None else ('亮' if w1['lit'] else '滅')}"
           f"（比率 {_cn(w1['ratio'])} vs p10 {_cn(w1['p10'])}）</td></tr>")
    trial_html = ("<div class='section'><h2>🧪 試用層與觀察名單 W1</h2><p><b>無警報權，只記錄。</b></p>"
                  f"<div class='scroll'><table><tr><th>項目</th><th>狀態</th></tr>{tr}</table></div></div>")
    watch_html = ""
    wt = data.get("watch")
    if wt:                                                              # [R365] 使用者 10-31：留神清單放網頁
        wr = "".join(f"<tr><td>{esc(str(r.get('id') or ''))} {esc(str(r.get('name') or ''))}</td><td>{'🟠 亮' if r.get('lit') else '⚪ 滅'}</td>"
                     f"<td>{esc(str(r.get('value') or '—'))}</td><td class='muted' style='font-size:12px'>{esc(str(r.get('rule') or ''))}</td></tr>"
                     for r in wt["rules"] if isinstance(r, dict))
        mismatch = "" if wt.get("light_date") == top["light_date"] else "　<span style='color:#b45309'>⚠ 同上面燈色日唔同</span>"
        watch_html = ("<div class='section'><h2>👀 留神清單（觀察名單 W2）</h2>"
                      f"<p><b>{esc(str(wt.get('level') or '—'))}</b>：亮 {esc(str(wt.get('lit', '—')))} / {len(wt['rules'])} 條（亮 ≥2 條＝加強留神）・燈色日 {esc(canary_date(wt.get('light_date')))}"
                      f"{mismatch}</p>"
                      f"<div class='scroll'><table><tr><th>規則</th><th>狀態</th><th>數值</th><th>條件</th></tr>{wr}</table></div>"
                      f"<p class='muted' style='font-size:12px'>{esc(str(wt.get('note') or '無警報權，唔改燈色。'))}</p></div>")

    def cell(pair):
        v, p = pair
        return "—" if v is None else (f"{v:,.1f}" + (f" / {p:,.1f}" if p else ""))
    t30 = "".join(
        f"<tr><td>{esc(canary_date(r['date']))}</td><td>{_cn(r['slope_9d'], 2, True)}</td><td>{_cn(r['slope_3m'], 2, True)}</td>"
        f"<td>{cell(r['vvix_over_p90'])}</td><td>{cell(r['move_over_p90'])}</td><td>{cell(r['axvi_over_p90'])}</td>"
        f"<td>{LIGHT_ICON.get(r['axis_short'] or '', '')} {esc(r['axis_short'] or '—')}</td><td>{LIGHT_ICON.get(r['axis_disaster'] or '', '')} {esc(r['axis_disaster'] or '—')}</td>"
        f"<td>{esc(r['yellow'] or '—')}</td></tr>" for r in data["rows30"])
    table_html = ("<div class='section'><h2>📅 最近 30 個交易日</h2><div class='scroll'><table>"
                  "<tr><th>日期</th><th>slope_9d</th><th>slope_3m</th><th>VVIX／p90</th><th>MOVE／p90</th><th>AXVI／p90</th>"
                  f"<th>短期軸</th><th>災難軸</th><th>黃</th></tr>{t30}</table></div></div>")
    cite = "".join(f"<pre style='white-space:pre-wrap; font-size:12.5px; line-height:1.6; margin:8px 0'>{esc(b)}</pre>" for b in data["cite"])
    cite_html = (f"<div class='section'><h2>🔁 T−1 回驗／📐 後驗（引用今日訊息原文）</h2>{cite or '<p class=muted>今日訊息冇呢兩段。</p>'}</div>")
    sl = "".join(f"<tr><td>{esc(canary_date(r.get('report_date')))}</td><td>{esc(canary_date(r.get('light_date')))}</td>"
                 f"<td style='font-family:monospace'>{esc(r.get('tg_sha1') or '—')}</td></tr>" for r in data["sent_log"])
    sent_html = ("<div class='section'><h2>📮 發送紀錄（最近 10 次）</h2><div class='scroll'><table>"
                 f"<tr><th>報告日</th><th>燈色日</th><th>tg_sha1</th></tr>{sl}</table></div></div>")
    full_html = ("<details class='fy-more'><summary>📨 今日 Telegram 全文（tg_daily.txt）</summary>"
                 f"<pre style='white-space:pre-wrap; font-size:12.5px; line-height:1.6; margin-top:10px'>{esc(data['tg_daily'])}</pre></details>")
    foot = (f"<p class='muted' style='font-size:12px'>{esc(CANARY_FOOTER)}　讀取時間 {esc(canary_hkt(data['fetched_utc']))}・"
            "JSON：<a href='?view=canary&amp;format=json'>?view=canary&amp;format=json</a></p>")
    body = (head + warn + print_toolbar_html("🐤 金絲雀・市場風險天氣預報") + f"<div class='section'>{cards}</div>" + axes_html + birds_html
            + trial_html + watch_html + table_html + cite_html + sent_html + full_html + foot)
    return html_page("金絲雀", body, head_extra=PRINT_CSS + "<script>setTimeout(function r(){if(window.__printing){setTimeout(r,600000)}else{location.reload()}},600000)</script>")


def handle_canary_get(req):
    try:
        data = canary_data()
    except Exception as exc:
        log_event(f"⚠️ [金絲雀頁失敗] {exc}", severity="WARNING", component="canary")
        data = {"status": "error", "message": "讀取失敗，請稍後再試。"}
    if req.args.get("format") == "json":
        return _json_response(canary_json(data), 200 if data.get("status") == "ok" else 503)
    return build_canary_page(data)


# =============================================================================
# [R201] 🐉 龍飛陣頁（?view=longfei；&format=json）：讀 GCS longfei/latest.json（R200 由 VM 每 5 分鐘推上嚟），
# 顯示階段、持倉、績效指標（勝率、盈虧比、獲利因子、每筆平均、最大回撤、Sharpe）、成交同最近決策。只讀、唔落單、
# 唔顯示戶口淨值或保證金。
# =============================================================================
LONGFEI_STALE_MIN = 15


def longfei_metrics(trades, key="points"):
    """由 CLOSE 紀錄計績效；key="points"（點）或 "pnl_hkd_gross"（HK$，跨產品合計用）；未扣佣金。
    Sharpe 用每日數值（按平倉日 HKT）年化 √252，少過 5 日唔計。"""
    closes = [t for t in trades if t.get("type") == "CLOSE" and isinstance(t.get(key), (int, float))]
    pts = [float(t[key]) for t in closes]
    n = len(pts)
    wins = [p for p in pts if p > 0]
    losses = [p for p in pts if p < 0]
    gw, gl = sum(wins), -sum(losses)
    avg_win = gw / len(wins) if wins else None
    avg_loss = gl / len(losses) if losses else None
    cum = peak = dd = 0.0
    for p in pts:
        cum += p
        peak = max(peak, cum)
        dd = max(dd, peak - cum)
    by_day = {}
    for t in closes:
        day = str(t.get("ts") or "")[:10]
        by_day[day] = by_day.get(day, 0.0) + float(t[key])
    days = list(by_day.values())
    sharpe = None
    if len(days) >= 5:
        m = sum(days) / len(days)
        sd = (sum((d - m) ** 2 for d in days) / (len(days) - 1)) ** 0.5
        sharpe = m / sd * (252 ** 0.5) if sd > 0 else None
    return {"trades": n, "wins": len(wins), "win_rate": len(wins) / n if n else None, "points": sum(pts),
            "avg_win": avg_win, "avg_loss": avg_loss, "rrr": avg_win / avg_loss if avg_win is not None and avg_loss else None,
            "profit_factor": gw / gl if gl > 0 else None, "expectancy": sum(pts) / n if n else None,
            "max_dd": dd if n else None, "sharpe": sharpe, "days": len(days)}


def _longfei_one(doc):
    trades = [t for t in (doc.get("trades") or []) if isinstance(t, dict)]
    age = (now_ts() - doc["received_ts"]) / 60 if isinstance(doc.get("received_ts"), (int, float)) else None
    state = {k: v for k, v in (doc.get("status") or {}).items()
             if k not in ("real_preflight", "sim_account", "real_account")}   # 戶口檢查、戶口淨值（R212）唔公開
    return {"state": state, "received_utc": doc.get("received_utc"), "age_min": age,
            "stale": age is None or age > LONGFEI_STALE_MIN, "metrics": longfei_metrics(trades),
            "metrics_hkd": longfei_metrics(trades, "pnl_hkd_gross"), "trades": trades,
            "decisions": [d for d in (doc.get("decisions") or []) if isinstance(d, dict)]}


LONGFEI_REAL_EXTRA = ["MHI"]          # 唔喺 LONGFEI_PRODUCTS 嘅真倉產品（VM 用合約代號 MHI 存）
LONGFEI_PAGE_REAL = ("MHI", "HSI")    # 使用者 11-18：龍飛陣頁真倉只顯示恒指；美股（10-19 QQQ／SPY）唔再顯示


def longfei_data():
    products, real = {}, {}
    for p in LONGFEI_PRODUCTS:
        doc = gcs_read_json(f"{LONGFEI_DIR}/{p}/latest.json", None)
        if doc is None and p == "HSI":                       # R200 舊位置（未分產品）
            doc = gcs_read_json(f"{LONGFEI_DIR}/latest.json", None)
        if isinstance(doc, dict):
            products[p] = _longfei_one(doc)
        rdoc = gcs_read_json(f"{_longfei_base(p, 'REAL')}/latest.json", None)   # [R209] 真倉
        if isinstance(rdoc, dict):
            real[p] = _longfei_one(rdoc)
    for p in LONGFEI_REAL_EXTRA:                             # 使用者 11-18：MHI 真倉存 longfei/real/MHI/，之前頁面冇讀
        rdoc = gcs_read_json(f"{_longfei_base(p, 'REAL')}/latest.json", None)
        if isinstance(rdoc, dict):
            real[p] = _longfei_one(rdoc)
    if not products and not real:
        return {"status": "empty", "message": "龍飛陣未有數據上載（程式啱啱開或者未開）。"}
    tot = lambda g: longfei_metrics([t for v in g.values() for t in v["trades"]], "pnl_hkd_gross")
    return {"status": "ok", "products": products, "total_hkd": tot(products), "real": real, "total_real_hkd": tot(real)}


def _lf_hkt(ts):
    """ISO（+08:00 或 UTC）→ 'MM-DD HH:MM' 香港時間。"""
    try:
        dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone(timedelta(hours=8)))
        return dt.astimezone(timezone(timedelta(hours=8))).strftime("%m-%d %H:%M")
    except (TypeError, ValueError):
        return "—"


def _lf_run(st):
    if st.get("halted"):
        return f"⛔ 今日已停機：{st.get('halt_reason') or ''}"
    if st.get("stopped"):
        return "⛔ STOP 檔：停機"
    if st.get("paused"):
        return "⏸ 暫停開新倉（風控 Ⓑ）"
    if st.get("foreign_qty"):
        return f"⏸ 即月有其他倉 {st.get('foreign_qty'):+}，停開新倉"
    return "✅ 運行中"


def _lf_card(title, value, desc=""):
    return (f"<div class='card'><div class='card-title'>{title}</div><div class='card-value'>{value}</div>"
            f"<div class='card-desc'>{desc}</div></div>")


def _lf_metric_cards(m, unit, fmt_val):
    pct = "—" if m["win_rate"] is None else f"{m['win_rate']:.0%}"
    sharpe = "—" if m["trades"] == 0 else ("樣本不足" if m["sharpe"] is None else f"{m['sharpe']:.2f}")
    f2 = lambda v: "—" if v is None else f"{v:.2f}"
    return ("<div class='grid'>"
            + _lf_card("勝率", pct, "贏嘅筆數 ÷ 總筆數")
            + _lf_card("盈虧比 RRR", f2(m["rrr"]), "平均贏 ÷ 平均蝕")
            + _lf_card("Sharpe ratio（年化）", sharpe, "每日平均 ÷ 標準差 × √252，要 ≥ 5 個交易日")
            + _lf_card("獲利因子", f2(m["profit_factor"]), "總贏 ÷ 總蝕")
            + _lf_card("每筆平均", fmt_val(m["expectancy"]), f"{unit}／筆")
            + _lf_card("最大回撤", "—" if m["max_dd"] is None else fmt_val(-m["max_dd"]), "累計由高位最大跌幅")
            + _lf_card("平均贏", fmt_val(m["avg_win"]), f"{unit}／筆")
            + _lf_card("平均蝕", "—" if m["avg_loss"] is None else fmt_val(-m["avg_loss"]), f"{unit}／筆")
            + "</div>")


def _lf_product_section(p, d, real=False):
    st, m = d["state"], d["metrics"]
    sid = f"lf-real-{p}" if real else f"lf-{p}"
    env = st.get("trd_env") or "—"
    stage = "模擬盤" if env == "SIMULATE" else ("真倉" if env == "REAL" else env)
    pos = st.get("pos")
    if pos:
        unit = "股" if p in LONGFEI_ETFS else "張"
        pos_txt = f"{'好倉' if pos.get('side', 0) > 0 else '淡倉'} {pos.get('qty')} {unit} @ {_cn(pos.get('entry'), 2 if p != 'HSI' else 0)}"
        pos_desc = f"止蝕 {_cn(pos.get('stop'), 2)}・止賺 {_cn(pos.get('target'), 2)}・{esc(_lf_hkt(pos.get('opened_at')))} 開"
    else:
        pos_txt, pos_desc = "冇", "空手"
    warn = ""
    if d["stale"] and real and not pos:          # [R247] 真倉程式按設定停咗（冇倉）：講明已停，唔當故障
        warn = (f"<p class='muted'><b>⏹ 真倉已停</b>：最後一次上載 {esc(_lf_hkt(d['received_utc']))}，停嗰陣冇倉；"
                "而家只跑模擬倉。下面係停之前嘅真倉紀錄。</p>")
    elif d["stale"]:
        age = d["age_min"]
        warn = ("<p style='color:#b45309'><b>⚠ 數據未更新</b>：上次收到 "
                f"{esc(_lf_hkt(d['received_utc']))}（{'—' if age is None else f'{age:.0f} 分鐘前'}），程式可能停咗。</p>")
    nd = 0 if p == "HSI" else 2
    top = ("<div class='grid'>"
           + _lf_card("階段", esc(stage), esc(_lf_run(st)))
           + (_lf_card("真倉筆數", str(m["trades"]), "已平倉") if real else
              _lf_card("模擬盤筆數", str(m["trades"]), "前向測試，同真倉並行"))
           + _lf_card("而家持倉", esc(pos_txt), pos_desc)
           + _lf_card("已平倉累計點數", "—" if not m["trades"] else _cn(m["points"], nd, sign=True),
                      f"合約 {esc(str(st.get('contract') or '—'))}；未扣佣金")
           + "</div>")
    rows, opens = "", {}
    for t in d["trades"]:
        if t.get("type") == "OPEN":
            opens[t.get("code")] = t
        elif t.get("type") == "CLOSE":
            o = opens.pop(t.get("code"), {})
            pt = t.get("points")
            color = "" if not isinstance(pt, (int, float)) else (" style='color:#15803d'" if pt >= 0 else " style='color:#dc2626'")
            rows += (f"<tr><td>{esc(_lf_hkt(t.get('opened_at') or o.get('ts')))}</td><td>{esc(_lf_hkt(t.get('ts')))}</td>"
                     f"<td>{'好' if t.get('side', 0) > 0 else '淡'}</td><td>{_cn(t.get('entry'), nd)}</td><td>{_cn(t.get('price'), nd)}</td>"
                     f"<td{color}>{_cn(pt, nd, sign=True)}</td><td>{esc(str(o.get('reason') or '')[:80])}</td>"
                     f"<td>{esc(str(t.get('reason') or '')[:60])}</td></tr>")
    trades_html = ("<h3>📒 成交紀錄</h3>"
                   + ("<div class='lf-scroll'><table><tr><th>開倉</th><th>平倉</th><th>方向</th><th>開倉價</th><th>平倉價</th>"
                      "<th>點數</th><th>入場理由</th><th>出場原因</th></tr>" + rows + "</table></div>" if rows else
                      "<p class='muted'>未有平倉成交。</p>"))
    drows = "".join(
        f"<tr><td>{esc(_lf_hkt(d2.get('ts')))}</td><td>{esc(str(d2.get('final') or '—'))}"
        f"{'（篩走）' if d2.get('gate') == 'SKIP' else ''}</td>"   # [R218] Haiku 話唔使睇，冇問決策模型
        f"<td>{_cn(d2.get('last'), nd)}</td><td>{esc(str(d2.get('reason') or '')[:120])}</td>"
        f"<td>{esc(str(d2.get('rejected') or ''))}</td></tr>" for d2 in reversed(d["decisions"][-5:]))
    dec_html = ("<h3>🧠 最近決策</h3>"
                + ("<div class='lf-scroll'><table><tr><th>時間</th><th>決定</th><th>價</th><th>理由</th><th>風控紀錄</th></tr>"
                   + drows + "</table></div>" if drows else "<p class='muted'>未有決策紀錄。</p>"))
    return (f"<div class='section' id='{sid}'><h2>{'💰 真倉・' if real else '🧪 模擬・'}{esc(p)}・"
            f"{esc(LONGFEI_PRODUCT_NAMES.get(p, p))}</h2>" + warn + top
            + "<h3>📊 績效指標（點）</h3>" + _lf_metric_cards(m, "點", lambda v: "—" if v is None else _cn(v, 1, sign=True))
            + trades_html + dec_html + "</div>")


def _lf_day(ts):
    """[R241] 平倉時間 → 交易日：香港時間凌晨 6 點前平倉計前一日（美股夜晚交易時段、恒指夜盤唔會拆開兩日）。"""
    try:
        dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone(timedelta(hours=8)))
        return (dt.astimezone(timezone(timedelta(hours=8))) - timedelta(hours=6)).date()
    except (TypeError, ValueError):
        return None


LONGFEI_PERIODS = (("每日總結", 10), ("每週總結", 8), ("每月總結", 6))


def longfei_period_rows(prods):
    """[R241] 使用者 10-19：總覽加每日／每週／每月總結。全部產品平倉按期間合計（HK$，未扣佣金）。
    回傳 {標題: [(期間, 筆數, 贏, 合計, 最好產品, 最好, 最差產品, 最差)]}，最新喺上面。"""
    keys = {"每日總結": lambda d: d.isoformat(),
            "每週總結": lambda d: (d - timedelta(days=d.weekday())).isoformat() + " 起",
            "每月總結": lambda d: d.strftime("%Y-%m")}
    out = {}
    for title, n in LONGFEI_PERIODS:
        agg = {}
        for p, d in prods.items():
            for t in d["trades"]:
                v, day = t.get("pnl_hkd_gross"), _lf_day(t.get("ts"))
                if t.get("type") != "CLOSE" or not isinstance(v, (int, float)) or day is None:
                    continue
                a = agg.setdefault(keys[title](day), {"n": 0, "w": 0, "sum": 0.0, "by": {}})
                a["n"] += 1
                a["w"] += v > 0
                a["sum"] += v
                a["by"][p] = a["by"].get(p, 0.0) + v
        rows = []
        for k in sorted(agg, reverse=True)[:n]:
            a = agg[k]
            best = max(a["by"].items(), key=lambda x: x[1])
            worst = min(a["by"].items(), key=lambda x: x[1])
            rows.append((k, a["n"], a["w"], a["sum"], best[0], best[1], worst[0], worst[1]))
        out[title] = rows
    return out


LONGFEI_ROLL_DAYS = 10


def longfei_rolling_rows(prods, window=LONGFEI_ROLL_DAYS, rows=10):
    """[R245] 使用者 10-19「加滾動 10 日 KPI 趨勢」：每個有平倉嘅交易日，計佢同之前共 window 個交易日嘅合計 KPI
    （扣費後，冇扣費數就用未扣費）。回傳 [(日, 筆數, 勝率, 每筆平均, 獲利因子, 合計)]，最新喺上面。"""
    by_day = {}
    for d in prods.values():
        for t in d["trades"]:
            v = t.get("pnl_hkd_net") if isinstance(t.get("pnl_hkd_net"), (int, float)) else t.get("pnl_hkd_gross")
            day = _lf_day(t.get("ts"))
            if t.get("type") == "CLOSE" and isinstance(v, (int, float)) and day is not None:
                by_day.setdefault(day, []).append(float(v))
    days = sorted(by_day)
    out = []
    for i in range(len(days) - 1, max(len(days) - 1 - rows, -1), -1):
        vals = [v for d in days[max(0, i - window + 1):i + 1] for v in by_day[d]]
        gw, gl = sum(v for v in vals if v > 0), -sum(v for v in vals if v < 0)
        out.append((days[i].isoformat(), len(vals), sum(v > 0 for v in vals) / len(vals), sum(vals) / len(vals),
                    gw / gl if gl > 0 else None, sum(vals)))
    return out


def _lf_rolling_html(prods):
    rows = longfei_rolling_rows(prods)
    if not rows:
        return "<h3>📈 滾動 10 日 KPI 趨勢</h3><p class='muted'>未有平倉成交。</p>"
    hk = lambda v: f"HK${v:+,.0f}"
    col = lambda v: " style='color:#15803d'" if v >= 0 else " style='color:#dc2626'"
    body = ""
    for i, (d, n, wr, avg, pf, sm) in enumerate(rows):
        prev = rows[i + 1][3] if i + 1 < len(rows) else None
        arrow = "" if prev is None else (" ▲" if avg > prev else (" ▼" if avg < prev else " ＝"))
        body += (f"<tr><td>{esc(d)}</td><td>{n}</td><td>{wr:.0%}</td><td{col(avg)}>{hk(avg)}{arrow}</td>"
                 f"<td>{'—' if pf is None else f'{pf:.2f}'}</td><td{col(sm)}>{hk(sm)}</td></tr>")
    return ("<h3>📈 滾動 10 日 KPI 趨勢</h3><div style='overflow-x:auto'><table><tr><th>截至</th><th>平倉筆數</th>"
            "<th>勝率</th><th>每筆平均</th><th>獲利因子</th><th>10 日合計</th></tr>" + body + "</table></div>"
            "<p class='muted' style='font-size:13px'>每行＝截至嗰日（連之前）最近 10 個有平倉嘅交易日合計；扣費後（舊紀錄冇扣費數就用未扣費）；"
            "▲▼ 係每筆平均同前一日比較。目標係呢條線一路向上，唔追單日。</p>")


def _lf_period_html(prods, real):
    hk = lambda v: f"HK${v:+,.0f}"
    col = lambda v: " style='color:#15803d'" if v >= 0 else " style='color:#dc2626'"
    parts = []
    for title, rows in longfei_period_rows(prods).items():
        body = "".join(f"<tr><td>{esc(k)}</td><td>{n}</td><td>{w / n:.0%}</td><td{col(sm)}>{hk(sm)}</td>"
                       f"<td>{esc(bp)} {hk(bv)}</td><td>{esc(wp)} {hk(wv)}</td></tr>"
                       for k, n, w, sm, bp, bv, wp, wv in rows)
        parts.append(f"<h3>🗓 {title}</h3>" + (
            "<div style='overflow-x:auto'><table><tr><th>期間</th><th>平倉筆數</th><th>勝率</th><th>合計</th>"
            "<th>最好產品</th><th>最差產品</th></tr>" + body + "</table></div>" if rows else "<p class='muted'>未有平倉成交。</p>"))
    return (f"<div class='section'><h2>🗓 {'真倉' if real else '模擬倉'}期間總結（全部產品合計，HK$）</h2>"
            + "<div class='lf-scroll'>" + _lf_rolling_html(prods) + "".join(parts) + "</div>"
            + "<p class='muted' style='font-size:13px'>按平倉時間計；香港時間凌晨 6 點前平倉計前一個交易日；每週由星期一起；"
              "未扣佣金；美股按 1 美元 = 7.8 港元。</p></div>")


LONGFEI_REAL_UNIT_HKD = 40000                 # [R262] 真倉每單（0.1 × 約 HK$40 萬權益）
LONGFEI_SIM_UNIT_HKD = 100000 * 7.8           # 模擬每單 US$100k（EWT、INDA US$50k、EZU、EWU、EWC US$30k 按比例）


def longfei_real_scaled(p, trades):
    """[R262] 使用者 10-20「加按真倉注碼換算」：模擬成績按真倉注碼縮細。
    美股：每單名義按比例縮到 HK$40k（US$50k 嗰幾隻＝HK$20k、US$30k＝HK$12k），即毛利 × 40k ÷ 780k，
    佣金唔縮（每單固定），照扣返模擬嗰份。HSI 真倉同模擬一樣 1 張，唔使換算。回傳扣費後合計，冇平倉回傳 None。"""
    k = 1.0 if p == "HSI" else LONGFEI_REAL_UNIT_HKD / LONGFEI_SIM_UNIT_HKD
    tot, n = 0.0, 0
    for t in trades:
        g = t.get("pnl_hkd_gross")
        if t.get("type") != "CLOSE" or not isinstance(g, (int, float)):
            continue
        net = t.get("pnl_hkd_net")
        fee = g - net if isinstance(net, (int, float)) else 0.0
        tot += g * k - fee
        n += 1
    return tot if n else None


def _lf_group(prods, total, real):
    """[R209] 一組（真倉或模擬倉）：總覽表、合計績效、逐產品。"""
    hk = lambda v: "—" if v is None else f"HK${v:+,.0f}"
    pre = "lf-real-" if real else "lf-"
    orow = ""
    order = list(LONGFEI_REAL_EXTRA) + LONGFEI_PRODUCTS if real else LONGFEI_PRODUCTS
    for p in order:
        d = prods.get(p)
        if not d:
            if not real:
                orow += f"<tr><td>{p}</td><td colspan='7' class='muted'>未開始</td></tr>"
            continue
        m, mh, st = d["metrics"], d["metrics_hkd"], d["state"]
        pos = st.get("pos")
        run = "⏹ 已停（冇倉）" if real and d["stale"] and not pos else _lf_run(st)   # [R247]
        orow += (f"<tr><td><a href='#{pre}{p}'>{p}</a></td><td>{esc(run)}</td>"
                 f"<td>{'—' if not pos else ('好' if pos.get('side', 0) > 0 else '淡') + ' ' + str(pos.get('qty'))}</td>"
                 f"<td>{m['trades']}</td><td>{'—' if m['win_rate'] is None else format(m['win_rate'], '.0%')}</td>"
                 f"<td>{'—' if not mh['trades'] else hk(mh['points'])}</td>"
                 + ("" if real else f"<td>{hk(longfei_real_scaled(p, d['trades']))}</td>")
                 + f"<td>{esc(_lf_hkt(d['received_utc']))}</td></tr>")
    title = "💰 真倉（真金白銀）" if real else "🧪 模擬倉（前向測試，同真倉並行）"
    overview = (f"<div class='section'><h2>{title}・總覽</h2><div style='overflow-x:auto'><table><tr><th>產品</th><th>狀態</th>"
                "<th>持倉</th><th>已平倉筆數</th><th>勝率</th><th>累計（HK$）</th>"
                + ("" if real else "<th>按真倉注碼（HK$，扣費）</th>") + "<th>更新</th></tr>" + orow + "</table></div>"
                + ("" if real else "<p class='muted' style='font-size:13px'>按真倉注碼：模擬每單 US$100k 當真倉每單 HK$40,000"
                   "（EWT、INDA HK$20,000；EZU、EWU、EWC HK$12,000），盈虧按比例縮細，佣金每單固定照扣；HSI 真倉同模擬一樣 1 張。</p>")
                + "</div>")
    scaled = [v for v in (longfei_real_scaled(p, d["trades"]) for p, d in prods.items()) if v is not None]
    tot = (f"<div class='section'><h2>📊 {'真倉' if real else '模擬倉'}合計績效（按 HK$）</h2>"
           + ("" if real or not scaled else
              f"<p><b>按真倉注碼換算（扣費）合計：{hk(sum(scaled))}</b>（真倉每單 HK$40,000 計）</p>")
           + _lf_metric_cards(total, "HK$", lambda v: hk(v))
           + "<p class='muted' style='font-size:13px'>美股 ETF 按 1 美元 = 7.8 港元換算；未扣佣金"
           + ("" if real else "同滑價") + "；樣本少時只供參考。</p></div>")
    secs = "".join(_lf_product_section(p, prods[p], real) for p in order if p in prods)
    kind = "real" if real else "sim"            # [R260] 真倉／模擬倉用唔同顏色框，一眼分得開
    banner = (f"<div class='lf-banner' id='lf-{kind}-top'>{'💰 真倉（真金白銀）' if real else '🧪 模擬倉（前向測試）'}</div>")
    return f"<div class='lf-grp lf-{kind}'>" + banner + overview + _lf_period_html(prods, real) + tot + secs + "</div>"


LONGFEI_CSS = (   # [R260] 使用者 10-20：真倉／模擬倉各區「全部都一樣款，好難搵」→ 分色框
    ".lf-grp{margin-bottom:28px}"
    ".lf-scroll{max-height:420px;overflow:auto;border:1px solid #e5e7eb;border-radius:8px}"   # 使用者 11-18：期間總結、成交紀錄、最近決策加捲軸
    ".lf-scroll th{position:sticky;top:0;background:#fff;z-index:1}"
    ".lf-banner{font-size:20px;font-weight:700;padding:10px 18px;border-radius:12px;margin:8px 0 14px;color:#fff}"
    ".lf-real .lf-banner{background:#b45309}.lf-sim .lf-banner{background:#1d4ed8}"
    ".lf-real .section{border-left:8px solid #d97706;background:#fffbeb}"
    ".lf-sim .section{border-left:8px solid #2563eb;background:#eff6ff}"
    ""  # [R255] 唔再跟手機深色模式（只轉部分底色，字睇唔清；使用者 10-21）
)


# [R284] 使用者 10-22：「寫成一頁人手交易守則，蝕緊嘅方向唔好加注，放喺網頁上；人手做錯即刻出警報提我」。
# 證據來自使用者富途成交 FIFO 配對（2026-06 至 10，龍飛陣 R268／R283，成交時區已更正）；只寫比率，唔寫金額。
# 「⏰ 會出警報」嗰幾條由 gcp_ib/auto_risk.py 逐次讀持倉檢查，發 Telegram。
MANUAL_RULES = [
    ("蝕緊嘅方向唔好加注", True,
     "倉位有浮蝕時，唔好再加同方向嘅單（攤平）。要加，只可以喺倉位有浮賺時順勢加。",
     "10-21 標普一路升，一個鐘內分 4 次加淡 ES／MES，最後喺高位全部止蝕，係近期最大單次虧損。"),
    ("開倉前寫低止蝕，止蝕只可以收緊", False,
     "落單嗰刻就決定止蝕位；之後只可以向有利方向移（收緊），唔好因為「等佢返嚟」而移遠。",
     "勝率約七成，但平均輸係平均贏嘅 3 至 8 倍：輸單冇及早止蝕。"),
    ("蝕緊嘅倉唔好拖過 1 日、唔好帶過夜", False,
     "揸超過 1 日嘅蝕倉整體大蝕。蝕緊就喺當日處理。",
     "持倉 > 1 日：獲利因子 0.25（10-22 前）；10-23 後樣本外 0.37（21 筆），方向重現。[R385] 原本「4 小時至 1 日最好」樣本外冇重現（4.9 → 1.1），使用者 11-17 決定刪走（IDEAS #11086）。"),
    ("贏單要揸，用移動止蝕跟住", False,
     "有浮賺、走勢未轉，就唔好賺少少就走；用移動止蝕鎖利。最賺錢嘅單多數係順勢沽空 HSI 揸 1 至 3 日。",
     "頭 10 大贏單有 9 筆係 HSI 順勢沽空，揸過夜。"),
    ("唔好逆當日走勢開倉", False,
     "做好要價位喺今日開市價上面、做淡要喺下面。逆住當日走勢開倉幾乎全部蝕。",
     "逆當日走勢：獲利因子 0.16（60 筆）；順當日走勢：1.26。做淡而且順當日走勢：3.28。"),
    ("唔好逆日線方向開倉", False,
     "日線升勢唔好沽空、日線跌勢唔好撈底做好；日線同當日方向一致先開。",
     "逆日線方向：獲利因子 0.08（37 筆）。"),
    ("沽期權變價內：喺行使價用期貨對沖", False,
     "沽出嘅 put／call 跌入價內，喺行使價附近用期貨對沖，鎖住損失，到期再一齊處理。",
     "10-22 HSI P23700 深度價內，喺 23,700 沽 1 張期貨對沖，鎖住咗大部分損失（做得啱嘅例子）。"),
]


# [R369] 使用者 11-15：「將以下文章放喺我人手交易筆記開多一版新」——守真《缸湖心法》（2026-11-8 芻稿），原文照錄，只做排版。
# [R370] 使用者 11-15：「變繁體字加emoji」——轉繁體（opencc s2hk＋人手修正），每節／每條前加 emoji；內容不改。
MANUAL_NOTES_V2 = """📜 開宗明義:
本文雖謂老生常談, 卻是筆者窮40餘年江湖經驗撮成, 或多或少可為後學者一點規範, 江湖兇險, 以之作警惕可也。
✍️ 守真
2026-11-8初稿於中國香港
🦁 前言:
期指乃金融衍生工具, 本為股票套戥及對沖而設計, 零和遊戲, 鄰之厚君之薄, 不可以等閒視之。金錢世界奉行叢林法則, 弱肉強食, 猶如獅子搏兔, 大戶必勝小戶, 錢多必贏錢少, 如何在獅口餘生, 甚或成長繁衍, 費煞思量; 非以狡兔三窟以避其魔爪, 再效偉人雋語心法, 以游擊戰克之, 鬥智鬥力, 缺一不為功, 智乃扭盡六壬, 逆向思維, 莫以常規而處之; 力乃借力打力, 智力, 耐力, 韌力, 及腳力, 勝了即跑, 伺機再戰; 記著鐵律: 袋左先對得住祖先, 唔去袋慎防穿褲袋。
📖 內文:
🎯 目的:  資本增值, 豐富生活
💰 目標:  投入本金98X
⚔️ 鐵律篇:  三大紀律 八項注意
🛡️ 1. 風險管理
💎 1.1 保本為先
💵 1.2 現金為王
📈 1.3 複利為主
🌊 1.4 順勢為上
♟️ 2. 策略戰術
🧠 2.1 運籌帷幄, 決勝千里, 智諸葛安居平五路
🍉 2.2 西瓜靠大邊, 財神附旺不附衰, 投資順勢行
📅 2.3 策略分長中短期, 間距可以年月日分
🔧 2.4 策略要以穩中求勝精神, 適時檢討, 即時糾錯
🌊 2.5 戰術以波幅求最大化勝果, 以牛皮上落為基本收益
🎯 2.6 戰術以實戰為主, 不崇尚空談, 以結果為依歸
📊 2.7 遇模稜兩可趨勢, 依歷年概率數據為參考, 不猜測
🏦 2.8 政經同源, 經濟以利率, 債息, 股息, 油價等作考量
🌍 2.9 政治以國家政策, 央行動向, 國際視野, 地緣政治, 突發新聞為參考基礎
🗺️ 2.10 再綜合資金流向, 板塊輪動, 黃金動向, 虛擬幣走勢, 及季節性因素等構建工作藍圖
🏰 2.11 選股要以有穩定現金流, 護城河, 肯派息, 有增長, 管理水平好, 及欠債比率合理的公司 
🚫 2.12 偽資產不能創造現金流, 切勿被五花八門資訊矇蔽 
⚖️ 2.13 投放比率以權重分配為佳, 切勿聚於一家減低風險 
🌾 2.14 地球稀有資源有限, 農產品亦受天氣主宰, 這些非人力所能控制, 這些不妨列入投資範疇 
🧘 3. 戒急用忍  
🏔️ 3.1 謀定而後動, 物以罕為貴, 登高方瞻遠
🤫 3.2 無聲勝有聲, 空鼓最大聲, 雜音多吹噓, 耳靜則心靈
🛤️ 3.3 避重就輕, 跟政策走, 不走歪路, 不走彎路
⚖️ 3.4 價格基於供求關係, 無所謂高低平貴標準, 超買超賣均正常, 極度水平則回頭, 物極必反
⛔ 3.5 寧願錯過, 不可做錯, 不可輕信人言, 老千股一入侯門深似海, 一路向下炒, 再大合併大供股, 手段殘酷永不翻身, 肯斬都冇人要; 皆因沒有事前研究及感性誤事,
🌫️ 3.6 不明朗市勢, 不動為宜, 冒進易逆市, 進退兩難
🏁 3.7 見好即收, 進退有度, 目標既達, 鳴金收兵,
🔍 3.8 捕捉拐點, 把握機遇, 做足準備功夫, 來時多有跡象
🎣 3.9 方向正確, 不妨守株待兔, 姜太公臨江垂釣候文王
⚡ 3.10 當機立斷, 猶疑間輕舟已過萬重山
🪜 3.11 一步登天難, 平步可青雲, 拾級而上, 緩急有致
📌 4. 八項注意
🔮 4.1 人無預測能力, 造物往往弄人, 天若有情天亦老, 切勿一廂情願; 但人卻有分析能力, 集數據統而計之, 雖謂滯後然亦可作為憑據而測之
🥢 4.2 人棄我不取, 籮底賣剩蔗
🐅 4.3 貨輕路走遠, 貨重沿途卸, 山路崎嶇多虎狼, 平安賴快跑
🎲 4.4 愛拼未必會贏, 不拼亦不會輸, 切勿孤注求勝
⚖️ 4.5 價格基於供求關係 收益繫於投入與回報
🪫 4.6 量力而為, 時刻留意倉底, 按金不足莫奈何
🔁 4.7 歷史往往重演, 皆因人類行為經常複製, 傷疤癒了就忘卻苦楚, 最易犯錯貪勝不知輸
🗡️ 4.8 做錯忍痛斬立決, 壯士斷臂保全身
⚔️ 5. 戰術漫談
🎯 5.1 順勢追殺也須保留倉位防反水, 亦步亦趨, 止賺上移, 穩紮穩打, 保持勝果
↩️ 5.2 逆勢以退為進, 逢二退一, 將成本上移, 沿路卸貨減損失, 且戰且走逆轉勝
⚠️ 5.3 溝貨平均成本法, 不能距離入貨價太近, 否則會被牢牢縛住, 雙重虧損
🏃 5.4 揸貨炒上也不能過重, 適當價位要放回些市場, 待後進者接力, 保持實力候機再吸, 步步為營, 揸到轉勢為止。就算回調也先吃了頭注。
📉 5.5 以平均線作買賣依據較有保險, 若幾條平均線扭在一起往往預兆後市會上或落, 這時Bollinger, SAR, RSI及MACD均處於中性狀態, 就不要買賣以防站錯邊, 但成交量可見端倪。
🗓️ 5.6 日線圖上升跌韻律, 週線, 月線走勢均可對實戰有參考價值。
📏 5.7 指數買賣以是日波幅內進行, 能感知高或低點則事半功倍。
🏁 5.8 可以用既定收入為戰鬥目標, 一旦達到鳴金收兵, 人性往往貪勝不知輸。
📰 5.9 每日突發新聞, 政府重要數據, 股票業績公佈均影響市場心態, 人同此心, 情緒行為, 或亢奮或沮喪, 不一而足, 視當時情況而定戰術。
💪 5.10 戰術林林總總, 但按金最少有三注, 前人金句: 贏谷輸縮數熟心毒
🪁 5.11 過夜才能賺大錢, 情況允許下可放紙鳶式去追求擴大利潤, 總之高利潤高風險是千古不易道理。
💬 6. 雋語心法
⛵ 6.1 任憑風浪起, 穩坐釣魚船, 方向正確, 不理小波浪, 使命必達
🔄 6.2 敵進我退, 敵退我打, 追漲殺跌, 順勢而行
🗿 6.3 敵軍圍困萬千重, 我自巋然不動, 大波浪市, 不明朗市勢, 謀定而後動
❄️ 6.4 牢騷太盛防腸斷, 任何情況下均要冷靜,
📚 6.5 沒有實地調查就沒有發言權, 深入分析研討才是致勝之道, 熟習股市走勢基本知識, 例如天線, 錘頭, 十字星, 頭肩頂, 平均線等理論基礎, 蓋因人人如是操作, 你不懂就落後於人, 就易受人誤導
🔭 6.6 風物長宜放眼量, 目標正確, 長線才可食大茶飯
🏹 6.7 宜將剩勇追窮寇, 追著趨勢買或沽, 直至轉勢為止
🌏 6.8 問蒼茫大地, 誰主沉浮? 萬物有主宰, 長幼有尊卑, 賓主有別, 事有緩急輕重, 賭博更分莊閒, 要認清形勢才能順勢得心應手。
🐂 6.9 風吹草低見牛羊, 好股壞股經不起時間考驗及數據分析, 時勢一到, 高下立見
🙅 6.10 賣仔莫摸頭, 一摸眼淚流, 不懊悔, 不抱怨, 向前看。
📱 6.11 有優勢而無準備不是優勢, 要熟習現行應用之APPS, 軟件操作程序及確保網絡通訊暢通以免一時急就章而引發手誤。
📈 6.12 歷史上股票指數長期向上, 縱有跌市及大調整, 過後一段時間都是恢復向上走勢. 這是人性向好看的必然心理, 所以就算期指設計為偏淡對沖, 但大體上買上是較為優勝; 當然要取決於當時的收益率是否符合或脫離現實水平; 總之不合理的事一定不會長久維持的。
🦈 6.13 散戶大多有畏高心理, 敢輸不敢贏, 大戶就捉正此人性弱點而製造走勢陷阱進行殺戮, 憑藉本身財雄勢大. 再配合所控制媒體發放消息, 製造一面倒單邊走勢, 升到你唔信, 或跌到你驚, 趕盡殺絕, 以震倉, 牛皮市, 黑白天鵝等多不勝數手段去達到財富轉移目的。時刻告誡:  財不入急門, 光棍佬教仔, 便宜莫貪, 一切量力而為可也。
🙏 6.14 偏見引致傲慢, 保持謙卑, 勝不驕, 敗不餒, 兼聽則明, 偏聽則暗, 將之視為一門生意, 細水長流, 穩中求勝。
⏳ 6.15 投資是把命運交給規律, 讓時間來將資產增值;    賭博是將命運交給運氣, 怎會一世咁好彩。
📊 6.16 讓數據說話, 感覺只一時
✋ 6.17 不熟不做, 手多必殃。
🛤️ 6.18 人間正道是滄桑, 寓意世間無一帆風順的事, 只要奮鬥堅持, 方向正確, 歷盡磨鍊, 經過時間考驗終成正果的, 這是有志者事竟成的道理。
💎 6.19 股票價格本是印證業績的, 但卻被人類行為而扭曲了, 往往好物沉歸底, 而須價值投資者去發掘。"""

# [R371] 使用者 11-15：「以下一段轉繁體字 加在網頁尾」——轉繁體（說、竟人手修正），原文照錄。
MANUAL_NOTES_V2_TAIL = """話說茲定下一個目標(夢想)HKD10000000，一年有240工作天，容錯率10%，就是240x0.8=192天，每天計劃贏50000，輸亦限在50000，那就是9600000了，以納指每點20US計即156HK=320點，以每日波幅動輒超300點來計，並非遙不可及的事啊!😁
萬里之行始於足下，一切要身體力行，持之以恆，寫在日記簿上，只要看準方向，戒急用忍，相信有志者事竟成，謀事在人，上天眷顧事必成，是以共勉。
這個奇想可否由程式去達成任務？"""

# [R372] 雋語心法逐條出處（使用者 11-15：「雋語心法 每一點都加上出處」）。查唔到確切出處嘅標「俗語」或「作者心得」。
SHOUZHEN_SOURCES = {
    # [R384] 使用者 11-17「改完後，寫典故，出處」：其餘章節逐條補典故／出處（不確定嘅標「俗語」或「化用」）
    "期指乃": "「鄰之厚，君之薄也」出自《左傳・僖公三十年》燭之武退秦師；「獅子搏兔，亦用全力」為俗語；「狡兔三窟」出自《戰國策・齊策》馮諼客孟嘗君；「扭盡六壬」為粵語俗語（六壬係古代占卜術）；「借力打力」為武術（太極）用語",
    "鐵律篇": "「三大紀律，八項注意」出自毛澤東為工農紅軍訂嘅軍紀（1928 年起陸續訂立，1947 年統一頒布）",
    "1.2": "投資格言「Cash is King（現金為王）」，1987 年股災後流行",
    "1.3": "「複利是世界第八大奇蹟」常被指為愛因斯坦所講（出處存疑）",
    "1.4": "投資格言「The trend is your friend（趨勢是你的朋友）」",
    "2.1": "「運籌帷幄之中，決勝千里之外」出自《史記・高祖本紀》劉邦讚張良；「安居平五路」出自《三國演義》第八十五回，諸葛亮安坐家中退五路兵",
    "2.2": "粵語俗語「西瓜靠大邊」；「財神附旺不附衰」為民間俗語",
    "2.11": "「護城河（economic moat）」係股神巴菲特（Warren Buffett）選股概念",
    "2.13": "投資格言「唔好將所有雞蛋放喺同一個籃」（分散投資）",
    "3.": "「戒急用忍」出自清康熙帝訓示皇四子胤禛（雍正）嘅話，雍正將佢寫成匾額自勉",
    "3.1": "「謀定而後動」化自《孫子兵法》「先謀後戰」；「物以罕為貴」化自俗語「物以稀為貴」；「登高方瞻遠」化自唐・王之渙《登鸛雀樓》「欲窮千里目，更上一層樓」",
    "3.2": "「此時無聲勝有聲」出自唐・白居易《琵琶行》；「空鼓最大聲」為作者化用粵語俗語「空桶最大聲」",
    "3.4": "「物極必反」化自《呂氏春秋・博志》「全則必缺，極則必反」",
    "3.5": "「侯門一入深如海，從此蕭郎是路人」出自唐・崔郊《贈去婢》",
    "3.9": "「守株待兔」出自《韓非子・五蠹》；「姜太公釣魚，願者上鈎」為歇後語，典出姜子牙渭水垂釣候周文王（《史記・齊太公世家》）",
    "3.10": "「兩岸猿聲啼不住，輕舟已過萬重山」出自唐・李白《早發白帝城》",
    "3.11": "「平步青雲」為成語，化自《史記・范雎蔡澤列傳》「不意君能自致於青雲之上」",
    "4.2": "「人棄我取，人取我與」出自《史記・貨殖列傳》白圭經商之道（作者反用為「人棄我不取」）；「籮底橙」「賣剩蔗」為粵語俗語，指揀剩嘅次貨",
    "4.3": "作者心得（行商俗諺：貨少走得遠、貨多沿路賣）",
    "4.6": "「度德而處之，量力而行之」出自《左傳・隱公十一年》",
    "4.7": "俗語「好了傷疤忘了痛」；「歷史總是重演」為常見格言",
    "4.8": "「蝮蛇螫手，壯士解腕」出自《三國志・魏書・陳泰傳》，後作「壯士斷臂」",
    "5.1": "「亦步亦趨」出自《莊子・田子方》；「穩紮穩打」為成語",
    "5.2": "作者心得（「逢二退一」為作者戰術）；「以退為進」為成語",
    "5.4": "「步步為營」出自《三國演義》第七十一回，黃忠用法正之計「步步為營」取定軍山",
    "5.5": "技術分析：保力加通道（John Bollinger）、拋物線 SAR 同 RSI（J. Welles Wilder）、MACD（Gerald Appel）",
    "5.8": "「鳴金收兵」為古代軍事用語（敲鑼收兵）",
    "5.10": "粵語投資俗語「贏谷輸縮」（贏就加注、輸就收細）",
    "5.11": "作者心得（「放紙鳶」比喻放長線、讓利潤奔跑）",
    "萬里之": "「千里之行，始於足下」出自《老子》第六十四章；「有志者事竟成」出自《後漢書・耿弇傳》；「謀事在人，成事在天」出自《三國演義》第一百零三回",
    "4.1": "「天若有情天亦老」：毛澤東《七律・人民解放軍佔領南京》（1949）（原句出自唐・李賀《金銅仙人辭漢歌》）",
    "6.1": "毛澤東（「任憑風浪起，穩坐釣魚船」；原為民間俗語）",
    "6.2": "毛澤東・游擊戰「十六字訣」（1928 井岡山）：「敵進我退，敵駐我擾，敵疲我打，敵退我追」",
    "6.3": "毛澤東《西江月・井岡山》（1928）：「敵軍圍困萬千重，我自巋然不動」",
    "6.4": "毛澤東《七律・和柳亞子先生》（1949）：「牢騷太盛防腸斷，風物長宜放眼量」",
    "6.5": "毛澤東《反對本本主義》（1930）：「沒有調查，沒有發言權」",
    "6.6": "毛澤東《七律・和柳亞子先生》（1949）：「風物長宜放眼量」",
    "6.7": "毛澤東《七律・人民解放軍佔領南京》（1949）：「宜將剩勇追窮寇，不可沽名學霸王」",
    "6.8": "毛澤東《沁園春・長沙》（1925）：「問蒼茫大地，誰主沉浮？」",
    "6.9": "北朝民歌《敕勒歌》：「天蒼蒼，野茫茫，風吹草低見牛羊」",
    "6.10": "粵語俗語：「賣仔莫摸頭，一摸眼淚流」",
    "6.11": "毛澤東《論持久戰》（1938）：「有優勢而無準備，不是真正的優勢」",
    "6.12": "作者心得（市場經驗）；「不合理的事一定不會長久」近似黑格爾「凡存在皆合理」之反語，非直接引文",
    "6.13": "粵語俗語：「財不入急門」；歇後語「光棍佬教仔——便宜莫貪」",
    "6.14": "「兼聽則明，偏聽則暗」出自《資治通鑑・唐紀》魏徵對唐太宗；「勝不驕，敗不餒」為俗語；「偏見引致傲慢」化自珍・奧斯汀《傲慢與偏見》",
    "6.15": "作者心得",
    "6.16": "作者心得（近似現代管理格言「讓數據說話」）",
    "6.17": "商界俗語「不熟不做」；「手多必殃」為粵語俗語",
    "6.18": "毛澤東《七律・人民解放軍佔領南京》（1949）：「天若有情天亦老，人間正道是滄桑」",
    "6.19": "作者心得（近似價值投資理念：價格短期受情緒扭曲、長期回歸業績）",
}




def _manual_tabs(cur):
    tabs = [("1", "📏 第一版：成交統計守則"), ("2", "📜 第二版：守真心法（2026-11-8 初稿）")]
    return "<div class='section' style='display:flex;gap:12px;flex-wrap:wrap'>" + "".join(
        f"<b>{esc(t)}</b>" if k == cur else f"<a href='?view=rules&v={k}'>{esc(t)}</a>" for k, t in tabs) + "</div>"


def build_manual_notes_v2_page():
    nav = page_nav("rules")
    head = f"<div class='nav'><div class='brand'><h1 class='page-title'>📜 人手交易筆記・守真心法</h1></div>{nav}</div>"
    out, sec, toc = [], [], []           # [R372] toc：(錨點, 標題)
    cur = {"id": None}
    def flush():
        if sec:
            sid = cur["id"]
            out.append(f"<div class='section' id='{sid}'>" if sid else "<div class='section'>")
            out.append("".join(sec) + "</div>"); sec.clear()
    def src(key):                        # [R384] 典故／出處一行
        note = SHOUZHEN_SOURCES.get(key)
        return f"<br><span class='muted' style='font-size:13px'>📖 出處：{esc(note)}</span>" if note else ""
    def start(title):
        flush(); cur["id"] = f"s{len(toc) + 1}"; toc.append((cur["id"], title))
    for raw in MANUAL_NOTES_V2.split("\n"):
        line = raw.strip()
        if not line:
            continue
        core = re.sub(r"^[^\w]+", "", line)   # [R370] 行首 emoji 唔影響判斷
        if re.match(r"^\d+\.\s+\S", core) and not re.match(r"^\d+\.\d", core):
            start(line); sec.append(f"<h2>{esc(line)}</h2>")
            hk = src(core.split()[0])
            if hk:
                sec.append(f"<p style='margin:0 0 6px'>{hk[4:]}</p>")
        elif re.match(r"^\d+\.\d+", core):
            extra = src(core.split()[0])
            sec.append(f"<p style='margin:6px 0;text-align:justify'>{esc(line)}{extra}</p>")   # [R373] 左右對齊
        elif re.match(r"^(開宗明義|前言|內文|内文|鐵律篇|铁律篇|目的|目標)\s*:", core):
            if core.startswith(("開宗明義", "前言", "內文", "内文")):
                start(line.rstrip(":： "))
            sec.append(f"<p><b>{esc(line)}</b>{src(core.split(':')[0].strip())}</p>")
        else:
            sec.append(f"<p style='text-align:justify'>{esc(line)}{src(core[:3])}</p>")
    start("🌟 後記：千萬之夢")
    sec.append("<h2>🌟 後記：千萬之夢</h2>" + "".join(
        f"<p style='text-align:justify'>{esc(l.strip())}{src(l.strip()[:3])}</p>" for l in MANUAL_NOTES_V2_TAIL.split("\n") if l.strip()))   # [R371]
    flush()
    toc_html = ("<div class='section'><h2>📑 目錄</h2><ul style='margin:0;padding-left:4px;list-style:none;line-height:1.9'>"
                + "".join(f"<li><a href='#{i}'>{esc(t)}</a></li>" for i, t in toc) + "</ul></div>")
    foot = "<p class='muted' style='font-size:13px'>使用者人手交易筆記，原文照錄（只修正明顯錯別字及日式異體字）；「📖 出處」係總指揮補充嘅典故，查唔到確切出處嘅標「俗語」、「化用」或「作者心得」。只係個人心法，唔係落單指令。</p>"
    return html_page("人手交易筆記・守真心法", head + _manual_tabs("2") + toc_html + "".join(out) + foot)


def build_manual_rules_page():
    nav = page_nav("rules")
    head = f"<div class='nav'><div class='brand'><h1 class='page-title'>📏 人手交易守則</h1></div>{nav}</div>"
    intro = ("<div class='section'><p>落單前睇一次。每條都係由你富途成交（2026 年 6 月至 10 月，FIFO 配對）整理出嚟，"
             "唔係理論。標住「⏰ 會出警報」嘅，做錯會即時（每次持倉檢查）發 Telegram 提你。</p></div>")
    tag = " <span style='font-size:13px;color:#c0392b'>⏰ 會出警報</span>"
    items = "".join(
        f"<div class='section'><h2>{i}. {esc(title)}{tag if alarm else ''}</h2>"
        f"<p>{esc(rule)}</p><p class='muted' style='font-size:13px'>證據：{esc(why)}</p></div>"
        for i, (title, alarm, rule, why) in enumerate(MANUAL_RULES, 1))
    foot = ("<p class='muted' style='font-size:13px'>只係紀律提醒，唔係落單指令。過往成交統計唔代表將來；"
            "樣本只得 5 個月。龍飛陣每月重新跑一次成交分析再更新。</p>")
    return html_page("人手交易守則", head + _manual_tabs("1") + intro + items + foot)


# [R258] 📐 分析圖（?view=charts；&format=json）：讀 GCS charts/index.json（scripts/charts_publish.py 由
# workflow charts_publish.yml 定時出圖上載）。使用者 10-23（經龍飛陣）：分析圖、報告放網頁，唔好只傳檔案。
CHARTS_INDEX = "charts/index.json"
CHARTS_MAX_PNG = 3_000_000


def charts_data():
    items = (gcs_read_json(CHARTS_INDEX, {}) or {}).get("items") or []
    items = sorted((it for it in items if isinstance(it, dict) and it.get("id")),
                   key=lambda it: str(it.get("updated_hkt") or ""), reverse=True)
    for it in items:
        it["data"] = gcs_read_json(it["json"], None) if it.get("json") else None
    return items


def _chart_png(name):
    """[R363] 回傳 (base64, 更新時間 HKT 字串)；圖唔存在或太大 → (None, None)。"""
    blob = _bucket().get_blob(name)
    if blob is None or (blob.size or 0) > CHARTS_MAX_PNG:
        return None, None
    upd = blob.updated.astimezone(HK_TZ).strftime("%m-%d %H:%M") if getattr(blob, "updated", None) else None
    return base64.b64encode(blob.download_as_bytes()).decode("ascii"), upd


def _chart_png_b64(name):
    return _chart_png(name)[0]


def _chart_upd_html(upd):
    """[R363] 使用者 10-30「每張圖隔離會有最新 update 時間」。"""
    return (f"<div style='font-size:13px;color:var(--muted);margin:2px 0 4px'>🔄 最新更新：<b>{esc(upd)} HKT</b></div>"
            if upd else "")


# [R259] 📝 龍飛陣分析：使用者 10-23（經龍飛陣）「每天在網頁上加一個我的分析欄，我看看你能否學到我」。
# 龍飛陣每日 08:20 HKT 寫 GCS ops/longfei/analyst/latest.json、daily/<日>.json、charts/<日>/*.png、scorecard.json。
ANALYST_PREFIX = "ops/longfei/analyst/"
_DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _md_inline(text):
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", esc(text))


def md_to_html(md):
    """龍飛陣分析用嘅細 Markdown：##／### 標題、- 列點、空行分段、**粗體**；其他照原文（已轉義）。"""
    out, para, items = [], [], []

    def flush():
        if para:
            out.append("<p>" + "<br>".join(para) + "</p>")
            para.clear()
        if items:
            out.append("<ul>" + "".join(f"<li>{x}</li>" for x in items) + "</ul>")
            items.clear()
    for raw in str(md or "").splitlines():
        line = raw.rstrip()
        if not line.strip():
            flush()
        elif line.startswith("### "):
            flush(); out.append(f"<h4>{_md_inline(line[4:])}</h4>")
        elif line.startswith("## "):
            flush(); out.append(f"<h3>{_md_inline(line[3:])}</h3>")
        elif line.lstrip().startswith(("- ", "* ")):
            if para:
                out.append("<p>" + "<br>".join(para) + "</p>"); para.clear()
            items.append(_md_inline(line.lstrip()[2:]))
        else:
            if items:
                out.append("<ul>" + "".join(f"<li>{x}</li>" for x in items) + "</ul>"); items.clear()
            para.append(_md_inline(line))
    flush()
    return "".join(out)


def analyst_data(day=None):
    name = f"{ANALYST_PREFIX}daily/{day}.json" if day else f"{ANALYST_PREFIX}latest.json"
    doc = gcs_read_json(name, None)
    score = gcs_read_json(ANALYST_PREFIX + "scorecard.json", None)
    days = sorted((b.name.rsplit("/", 1)[-1][:-5] for b in _bucket().list_blobs(prefix=ANALYST_PREFIX + "daily/")
                   if b.name.endswith(".json")), reverse=True)
    return {"doc": doc, "scorecard": score, "days": [d for d in days if _DAY_RE.match(d)][:60]}


def _analyst_call_txt(c):
    if c.get("kind") == "bias":
        return {1: "偏好 ↑", -1: "偏淡 ↓", 0: "橫盤 ↔"}.get(c.get("dir"), "—")
    lv = c.get("level")
    return f"{esc({'support': '支撐', 'resistance': '壓力', 'target': '目標'}.get(c.get('kind'), c.get('kind') or ''))} {lv:,}" if isinstance(lv, (int, float)) else esc(c.get("kind") or "—")


def _rate_pct(r):
    return f"{r * 100:.0f}%" if isinstance(r, (int, float)) else "—"


# [R268] 使用者 10-26：分析圖頁刪「（技術分析僅供參考，非投資建議；龍飛陣 AI 交易不讀此欄。）」；舊分析都要濾走
_ANALYST_DISCLAIMER_RE = re.compile(r"\n*[（(]?技術分析僅供參考[^\n]*")


def _analyst_md(md):
    return md_to_html(_ANALYST_DISCLAIMER_RE.sub("", md or ""))


_ANALYST_TF = (("_1d", "日線圖（每支 K＝1 日）"), ("_4h", "240 分鐘圖（4 小時 K 線）"),
                ("_4h_fib", "240 分鐘圖（4 小時 K 線・斐波那契）"), ("_1d_fib", "日線圖（每支 K＝1 日・斐波那契）"), ("_1h", "60 分鐘圖"),
                ("_30m", "30 分鐘圖"), ("_15m", "15 分鐘圖"), ("_5m", "5 分鐘圖"))


def _analyst_tf_label(path):
    """[R352] 使用者 10-28「每日總結分析圖表，記得註明是多少分鐘圖表」：由檔名（…_4h.png）判斷時間框架。"""
    name = str(path).rsplit("/", 1)[-1].rsplit(".", 1)[0].removesuffix("_fib")   # [R362] …_4h_fib.png
    return next((lab for suf, lab in _ANALYST_TF if name.endswith(suf)), "")


def _analyst_imgs(doc):
    imgs = ""
    for mkt, paths in (doc.get("charts") or {}).items():
        cells = ""
        for path in (paths or [])[:2]:
            b64 = upd = None
            if isinstance(path, str) and path.startswith(ANALYST_PREFIX):
                try:
                    b64, upd = _chart_png(path)
                except Exception as exc:
                    log_event(f"⚠️ [分析圖讀取失敗] {path}: {exc}", severity="WARNING", component="charts")
            cap = _analyst_tf_label(path)
            cells += (f"<div style='margin:0 0 12px'>"                    # 使用者 10-29：同 HSI 一樣一張一行，唔並排
                      + (f"<div style='font-weight:bold;color:var(--warning);margin:2px 0'>🕒 {esc(cap)}</div>" if cap else "")
                      + _chart_upd_html(upd)
                      + f"<img alt='{esc(path)}' style='width:100%;height:auto;border-radius:6px' "
                      f"src='data:image/png;base64,{b64}'></div>" if b64 else "")
        if cells:
            imgs += f"<h3>{esc(mkt)}</h3><div>{cells}</div>"
    return imgs


def _analyst_res(r):   # 龍飛陣 pack.py：未到期 null；到期 {"ok": bool, "detail": "..."}
    if r is None:
        return "⏳"
    ok = r.get("ok") if isinstance(r, dict) else r
    mark = "✅" if ok is True else "❌" if ok is False else "—"
    detail = r.get("detail") if isinstance(r, dict) else None
    return mark + (f" <span class='muted' style='font-size:12px'>{esc(detail)}</span>" if detail else "")


def _analyst_calls_table(calls, with_date=True):
    rows = "".join(
        (f"<tr><td>{esc(c.get('date'))}</td>" if with_date else "<tr>")
        + f"<td>{esc(c.get('market'))}</td><td>{_analyst_call_txt(c)}</td>"
        f"<td style='text-align:right'>{esc(c.get('horizon'))} 日</td><td>{esc(c.get('why'))}</td>"
        f"<td>{_analyst_res(c.get('result'))}</td></tr>"
        for c in calls)
    if not rows:
        return ""
    return ("<table><tr>" + ("<th>日期</th>" if with_date else "")
            + f"<th>市場</th><th>判斷</th><th style='text-align:right'>期限</th><th>理由</th><th>結果</th></tr>{rows}</table>")


def _analyst_summary_table(sc):
    summ = sc.get("summary") or {}
    srows = "".join(
        f"<tr><td>{esc(k)}</td><td style='text-align:right'>{esc(v.get('hit'))}／{esc(v.get('n'))}</td>"
        f"<td style='text-align:right'>{_rate_pct(v.get('rate'))}</td></tr>"
        if isinstance(v, dict) else f"<tr><td>{esc(k)}</td><td colspan='2'>{esc(v)}</td></tr>" for k, v in summ.items())
    return (f"<table><tr><th>類別</th><th style='text-align:right'>命中／已到期</th><th style='text-align:right'>命中率</th></tr>{srows}</table>" if srows
            else "<p class='muted'>未有到期嘅判斷。</p>")


# [R360] 使用者 10-29「有計分結果，在網頁通知，等人入去看」：pack.py score 有新到期結果就寫 new_results／new_at，
# 3 日內導覽列「📝 龍飛陣分析」加 🔴，分析頁頂列出新結果。scorecard 讀取 10 分鐘快取，讀唔到就當冇。
ANALYST_NEW_DAYS = 3
_analyst_new_cache = {"ts": 0.0, "data": None}


def _analyst_new_results(sc=None):
    """回傳 {"at": ISO, "items": [...]}（new_at 喺 ANALYST_NEW_DAYS 日內），否則 None。"""
    if sc is None:
        now = time.time()
        if now - _analyst_new_cache["ts"] < 600:
            return _analyst_new_cache["data"]
        try:
            sc = gcs_read_json(ANALYST_PREFIX + "scorecard.json", None) or {}
        except Exception:
            sc = {}
        _analyst_new_cache["ts"] = now
        _analyst_new_cache["data"] = res = _analyst_new_results(sc)
        return res
    at, items = sc.get("new_at"), sc.get("new_results") or []
    try:
        fresh = at and datetime.now(timezone.utc) - datetime.fromisoformat(str(at).replace("Z", "+00:00")) < timedelta(days=ANALYST_NEW_DAYS)
    except ValueError:
        fresh = False
    return {"at": at, "items": items} if fresh and items else None


def _analyst_new_banner(sc):
    new = _analyst_new_results(sc)
    if not new:
        return ""
    items = new["items"]
    hit = sum(1 for c in items if isinstance(c.get("result"), dict) and c["result"].get("ok") is True)
    try:
        when = datetime.fromisoformat(str(new["at"]).replace("Z", "+00:00")).astimezone(HK_TZ).strftime("%m-%d %H:%M")
    except ValueError:
        when = "—"
    return ("<div style='background:#fff4e5;border-left:4px solid var(--warning);border-radius:6px;padding:8px 12px;margin:6px 0 10px'>"
            f"<b>🔴 新計分結果（{esc(when)} HKT）</b>：{len(items)} 條到期，✅ {hit}　❌ {len(items) - hit}"
            + _analyst_calls_table(items) + "</div>")


# [R350] 使用者 10-28「計分卡有什麼用？用白話寫出來」→「以上文字放在網頁上」：計分卡上面嘅白話說明（而家嘅情況按 scorecard 動態寫）
ANALYST_SCORECARD_HELP = (
    "<div style='background:#f6f8fa;border-radius:8px;padding:10px 14px;font-size:13px;margin:6px 0 10px'>"
    "<p style='margin:0 0 6px'><b>計分卡有咩用？</b>將分析入面每一個預測記低，到期後自動對答案，睇吓分析準唔準、值唔值得信。</p>"
    "<p style='margin:6px 0 2px'><b>點樣運作</b></p><ol style='margin:0 0 6px 18px;padding:0'>"
    "<li>每日分析會寫低幾個具體價位，例如「恒指 23,309 係壓力位」「VIX 16.29 係支撐位」。</li>"
    "<li>每個預測定咗期限（通常 5 個交易日）。</li>"
    "<li>到期後程式自動用收市價核對：話係壓力而價格冇收穿 → ✅ 對；收穿咗 → ❌ 錯；支撐位就倒轉。</li>"
    "<li>累積落嚟就計到命中率。</li></ol>"
    "<p style='margin:6px 0 2px'><b>有咩用</b></p><ul style='margin:0 0 6px 18px;padding:0'>"
    "<li><b>知道信得幾多</b>：做咗幾十條得一半啱，同擲銅錢差唔多，就唔好靠佢做決定；長期七成以上啱，先有參考價值。</li>"
    "<li><b>唔會淨係記住贏嗰次</b>：人好容易只記得估中嘅，計分卡連估錯都記晒。</li>"
    "<li><b>知道邊方面強、邊方面弱</b>：可以分開睇恒指、美股、VIX，或者支撐定壓力邊樣準啲，等龍飛陣知道要改善邊度。</li>"
    "<li><b>將來決定用唔用</b>：龍飛陣嘅 AI 交易而家唔睇呢欄分析；計分卡證明真係準，先考慮畀交易參考，唔準就只當資訊睇。</li></ul>"
    "<p style='margin:6px 0 0'><b>而家嘅情況</b>：{status}大約要累積到 30 條以上已到期，先睇得出準唔準。</p></div>")


def _analyst_scorecard_status(sc):
    calls = sc.get("calls") or []
    done = sum(1 for c in calls if c.get("result") is not None)
    if not done:
        return f"記低咗 {len(calls)} 條預測，全部未到期，所以命中率仲係空白。"
    return f"記低咗 {len(calls)} 條預測，{done} 條已到期，{len(calls) - done} 條未到期。"


def build_analyst_section(a):
    doc, sc = a.get("doc"), a.get("scorecard") or {}
    if not doc:
        return "<div class='section'><h2>📝 龍飛陣分析</h2><p class='muted'>暫時未有分析。</p></div>"
    imgs = _analyst_imgs(doc)
    crows = _analyst_calls_table((sc.get("calls") or [])[-40:][::-1])
    score_html = ("<h3>🎯 計分卡</h3>" + _analyst_new_banner(sc) + ANALYST_SCORECARD_HELP.format(status=esc(_analyst_scorecard_status(sc)))
                  + _analyst_summary_table(sc)
                  + f"<p class='muted' style='font-size:13px'>未到期：{esc(sc.get('pending', 0))} 條</p>" + crows)
    hist = "　".join(f"<a href='?view=analyst&day={d}'>{d}</a>" if d != doc.get("date") else f"<b>{d}</b>" for d in a.get("days") or [])
    return (f"<div class='section'><h2>📝 龍飛陣分析・{esc(doc.get('date'))}</h2>"
            f"<p><b>{esc(doc.get('title'))}</b></p>"
            f"<p class='muted' style='font-size:13px'>龍飛陣學你嘅思路每日寫（{esc(doc.get('generated_hkt') or '—')} HKT）"
            f"　<a href='?view=analyst'>📝 全部日子</a></p>"
            f"{_analyst_md(doc.get('markdown'))}{imgs}{score_html}"
            + (f"<h3>🗂 歷史</h3><p>{hist}</p>" if hist else "") + "</div>")


# [R329] 📝 龍飛陣分析頁（?view=analyst；&day=；&format=json）：使用者 10-26「把網址加到首頁導航，每天一路加上去，
# 不要將舊的刪除，我要看到你的過程能否學到我」。所有 daily/<日>.json 由新到舊全部列出（唔設上限）；
# 最新一篇（或 &day= 指定嗰篇）展開連圖，其餘摺埋只有文字＋當日判斷結果（圖要撳入去先載，免得頁面太大）。
def analyst_history():
    names = sorted((b.name for b in _bucket().list_blobs(prefix=ANALYST_PREFIX + "daily/")
                    if b.name.endswith(".json") and _DAY_RE.match(b.name.rsplit("/", 1)[-1][:-5])), reverse=True)
    docs = []
    for name in names:
        try:
            doc = gcs_read_json(name, None)
        except Exception as exc:
            log_event(f"⚠️ [龍飛陣分析讀取失敗] {name}: {exc}", severity="WARNING", component="analyst")
            doc = None
        if isinstance(doc, dict):
            doc.setdefault("date", name.rsplit("/", 1)[-1][:-5])
            docs.append(doc)
    return {"docs": docs, "scorecard": gcs_read_json(ANALYST_PREFIX + "scorecard.json", None)}


def _analyst_day_tally(calls):
    done = [c for c in calls if isinstance(c.get("result"), dict)]
    hit = sum(1 for c in done if c["result"].get("ok") is True)
    return hit, len(done), len(calls) - len(done)


def _analyst_scroll(html):
    """[R387] 使用者 11-18「龍飛陣分析所有格都加捲軸」：每格內容包一個捲動框。"""
    return ("<div style='max-height:520px; overflow:auto; border:1px solid rgba(128,128,128,.35); border-radius:6px; "
            f"padding:4px 10px; margin:6px 0 0'>{html}</div>")


def build_analyst_page(h, open_day=None, err=None):
    nav = page_nav("analyst")
    head = (f"<div class='nav'><div class='brand'><h1 class='page-title'>📝 龍飛陣分析</h1></div>{nav}</div>"
            "<p style='margin:4px 0 8px'><a href='?view=posts'>✍️ 每日九篇（ES／NQ／恒指 × 盤前／盤中／盤後 PDF）→</a>"
            "　<a href='?view=user_notes'>📄 龍飛分析原文（PDF）→</a></p>")
    if err:
        return html_page("龍飛陣分析", head + f"<div class='section'>{esc(err)}</div>")
    docs, sc = h.get("docs") or [], h.get("scorecard") or {}
    by_day = {}
    for c in sc.get("calls") or []:
        by_day.setdefault(c.get("date"), []).append(c)
    open_day_req = open_day if open_day in {d.get("date") for d in docs} else None   # 有 &day= 先展開嗰篇連圖
    open_day = open_day_req or (docs[0].get("date") if docs else None)
    trows = ""
    for d in docs:
        hit, n, pend = _analyst_day_tally(by_day.get(d.get("date")) or d.get("calls") or [])   # 計分卡未計到嘅新篇：全部當未到期
        trows += (f"<tr><td><a href='?view=analyst&day={esc(d.get('date'))}#d-{esc(d.get('date'))}'>{esc(d.get('date'))}</a></td>"
                  f"<td>{esc(d.get('title'))}</td><td style='text-align:right'>{hit}／{n}</td>"
                  f"<td style='text-align:right'>{_rate_pct(hit / n) if n else '—'}</td><td style='text-align:right'>{pend}</td></tr>")
    top = ("<div class='section'><h2>🎯 學得點：計分卡</h2>" + _analyst_scroll(
           "<p class='muted' style='font-size:13px'>龍飛陣學你嘅思路每日寫（星期二至六 08:20 HKT），舊嘅全部保留；"
           "每篇嘅判斷到期後由程式對照真實收市自動計分。</p>"
           + _analyst_new_banner(sc)                                                     # [R360] 新計分結果提示
           + ANALYST_SCORECARD_HELP.format(status=esc(_analyst_scorecard_status(sc)))   # [R350b] 分析頁都加白話說明
           + _analyst_summary_table(sc)
           + "<h3>📈 逐篇命中</h3><table><tr><th>日期</th><th>標題</th><th style='text-align:right'>命中／已到期</th>"
           f"<th style='text-align:right'>命中率</th><th style='text-align:right'>未到期</th></tr>{trows}</table>") + "</div>")
    # [R391] 每日合併分析 11-19 起停出。[R392] 使用者 11-19「將每日九篇放喺最頂，等讀者可以根據需要撳入去 PDF 睇，之前嘅分析擺喺之後」
    posts, perr = _ai_posts_load()
    ptab = _ai_posts_tables(posts, max_days=7)
    body = ("<div class='section'><h2>✍️ 每日九篇（ES／NQ／恒指 × 盤前／盤中／盤後）</h2>"
            "<p class='muted' style='font-size:13px'>撳入去開 PDF；最近 7 日，舊嘅去 <a href='?view=posts'>全部每日九篇 →</a>。只是分析，不是落單指令。</p>"
            + (f"<p>{esc(perr)}</p>" if perr else "") + _analyst_scroll(ptab or "<p class='muted'>暫時未有。</p>") + "</div>")
    old = ""
    for d in docs:
        day = d.get("date")
        calls = _analyst_calls_table(by_day.get(day) or [], with_date=False) or _analyst_calls_table(d.get("calls") or [], with_date=False)
        inner = (f"<p class='muted' style='font-size:13px'>寫於 {esc(d.get('generated_hkt') or '—')} HKT</p>"
                 + _analyst_md(d.get("markdown")) + (f"<h3>🎯 本篇判斷</h3>{calls}" if calls else ""))
        imgs = _analyst_imgs(d) if day == open_day and day == (open_day_req or "") else f"<p><a href='?view=analyst&day={esc(day)}#d-{esc(day)}'>🖼 睇當日圖</a></p>"
        old += (f"<div id='d-{esc(day)}'><details{' open' if day == open_day_req else ''}><summary><b>📝 {esc(day)}・{esc(d.get('title'))}</b></summary>"
                + _analyst_scroll(f"{inner}{imgs}") + "</details></div>")
    body += ("<div class='section'><h2>📚 之前嘅每日分析（已停出）</h2>"
             "<p class='muted' style='font-size:13px'>撳標題展開；11-19 起改為上面每日九篇。</p>" + old + "</div>")
    return html_page("龍飛陣分析", head + body + top, "<meta http-equiv='refresh' content='900'>")   # [R389] 使用者 11-19「計分卡喺最底」


# 使用者 11-02「我每一次嘅文章同埋圖片將佢變成一個PDF放在網上，等我每一次睇返原文都會睇到」：
# 龍飛陣用 scripts/longfei_note_pdf.py 將原文＋圖印成 PDF，放 ops/longfei/analyst/user_notes/（index.json 列清單）。
USER_NOTES_PREFIX = ANALYST_PREFIX + "user_notes/"
_NOTE_FILE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}_\d{4}\.pdf$")
USER_NOTE_MAX_PDF = 20 * 1024 * 1024


def handle_user_notes_get(req):
    """?view=user_notes：清單；&f=<YYYY-MM-DD_HHMM.pdf>：直接開 PDF。"""
    from flask import Response
    f = req.args.get("f") or ""
    if f:
        if not _NOTE_FILE_RE.match(f):
            return Response("檔名唔啱", status=400, mimetype="text/plain")
        blob = _bucket().get_blob(USER_NOTES_PREFIX + f)
        if blob is None or (blob.size or 0) > USER_NOTE_MAX_PDF:
            return Response("搵唔到", status=404, mimetype="text/plain")
        return Response(blob.download_as_bytes(), mimetype="application/pdf",
                        headers={"Content-Disposition": f"inline; filename={f}"})
    try:
        items, err = gcs_read_json(USER_NOTES_PREFIX + "index.json", None) or [], None
    except Exception as exc:
        log_event(f"⚠️ [使用者原文清單失敗] {exc}", severity="WARNING", component="analyst")
        items, err = [], "讀取失敗，請稍後再試。"
    if req.args.get("format") == "json":
        return jsonify({"status": "error" if err else "ok", "notes": items})
    head = (f"<div class='nav'><div class='brand'><h1 class='page-title'>📄 龍飛分析原文（PDF）</h1></div>"
            f"{page_nav('analyst')}</div>")
    rows = "".join(f"<tr><td>{esc(it.get('posted_hkt'))}</td>"
                   f"<td><a href='?view=user_note&f={esc(it.get('file'))}' target='_blank'>{esc(it.get('title'))}</a></td>"
                   f"<td style='text-align:right'>{esc(it.get('images'))}</td></tr>"
                   for it in items if isinstance(it, dict) and _NOTE_FILE_RE.match(str(it.get('file') or '')))
    body = (f"<div class='section'><p class='muted'>每篇原文同圖原封不動印成 PDF（新到舊）；龍飛陣分析欄嘅摘要見 "
            f"<a href='?view=analyst'>龍飛陣分析 →</a></p>"
            + (f"<p>{esc(err)}</p>" if err else "")
            + (f"<table><tr><th>貼出時間（HKT）</th><th>文章</th><th>圖</th></tr>{rows}</table>" if rows
               else "<p class='muted'>暫時未有。</p>") + "</div>")
    return html_page("龍飛分析原文", head + body)



# [R389] 使用者 11-19「每日恆指 ES NQ 寫盤前 盤中 盤後俾我核對，即係每日你要寫九篇，每篇用 PDF 寫完之後 upload 喺網頁度，想睇就入去」：
# 分析專欄用 scripts/analyst_post_pdf.py 印 PDF 放 ops/longfei/analyst/posts/（index.json）。?view=posts 按日列 3×3 表；&f= 開 PDF。
AI_POSTS_PREFIX = ANALYST_PREFIX + "posts/"
_AI_POST_RE = re.compile(r"^\d{4}-\d{2}-\d{2}_(ES|NQ|HSI)_(premarket|intraday|close)\.pdf$")
AI_POST_MARKETS = (("HSI", "恒指"), ("ES", "ES"), ("NQ", "NQ"))
AI_POST_KINDS = (("premarket", "盤前"), ("intraday", "盤中"), ("close", "盤後"))


def _ai_posts_load():
    try:
        items, err = gcs_read_json(AI_POSTS_PREFIX + "index.json", None) or [], None
    except Exception as exc:
        log_event(f"⚠️ [每日九篇清單失敗] {exc}", severity="WARNING", component="analyst")
        items, err = [], "讀取失敗，請稍後再試。"
    return [it for it in items if isinstance(it, dict) and _AI_POST_RE.match(str(it.get("file") or ""))], err


def _ai_posts_tables(items, max_days=None):
    """每日九篇：按日（新到舊）一個 3×3 表，每格撳入去開 PDF。"""
    by_day = {}
    for it in items:
        by_day.setdefault(str(it.get("date")), {})[(it.get("market"), it.get("kind"))] = it
    tables = ""
    for day in sorted(by_day, reverse=True)[:max_days]:
        rows = ""
        for mk, mlab in AI_POST_MARKETS:
            cells = ""
            for kd, klab in AI_POST_KINDS:
                it = by_day[day].get((mk, kd))
                cells += (f"<td><a href='?view=post&f={esc(it.get('file'))}' target='_blank'>📄 {klab}</a>"
                          f"<div class='muted' style='font-size:12px'>{esc(it.get('posted_hkt'))}</div></td>"
                          if it else "<td class='muted'>—</td>")
            # [R393] 使用者 11-19：「恒指 ES NQ 字體要一致」——市場名同一隻字型（中英都由同一個 CJK 字型出）
            rows += (f"<tr><td style=\"font-family:'Microsoft JhengHei','PingFang TC','Noto Sans TC','Noto Sans CJK TC',sans-serif;"
                     f"font-weight:700;font-size:15px\">{mlab}</td>{cells}</tr>")
        tables += (f"<h3>{esc(day)}</h3><table><tr><th></th><th>盤前</th><th>盤中</th><th>盤後</th></tr>{rows}</table>")
    return tables


def handle_ai_posts_get(req):
    """?view=posts：按日列 ES／NQ／恒指 × 盤前／盤中／盤後；&f=<日_市場_種類.pdf>：直接開 PDF。"""
    from flask import Response
    f = req.args.get("f") or ""
    if f:
        if not _AI_POST_RE.match(f):
            return Response("檔名唔啱", status=400, mimetype="text/plain")
        blob = _bucket().get_blob(AI_POSTS_PREFIX + f)
        if blob is None or (blob.size or 0) > USER_NOTE_MAX_PDF:
            return Response("搵唔到", status=404, mimetype="text/plain")
        return Response(blob.download_as_bytes(), mimetype="application/pdf",
                        headers={"Content-Disposition": f"inline; filename={f}"})
    items, err = _ai_posts_load()
    if req.args.get("format") == "json":
        return jsonify({"status": "error" if err else "ok", "posts": items})
    head = (f"<div class='nav'><div class='brand'><h1 class='page-title'>✍️ 每日九篇（PDF）</h1></div>"
            f"{page_nav('analyst')}</div>")
    tables = _ai_posts_tables(items)
    body = (f"<div class='section'><p class='muted'>分析專欄每日寫 ES、NQ、恒指 × 盤前、盤中、盤後，每篇印成 PDF（新到舊；"
            f"美股用美東交易日，恒指用香港日期）。只是分析，不是落單指令。<a href='?view=analyst'>龍飛陣分析 →</a></p>"
            + (f"<p>{esc(err)}</p>" if err else "")
            + (tables or "<p class='muted'>暫時未有。</p>") + "</div>")
    return html_page("每日九篇", head + body)

def handle_analyst_get(req):
    day = req.args.get("day") or None
    day = day if day and _DAY_RE.match(day) else None
    try:
        h, err = analyst_history(), None
    except Exception as exc:
        log_event(f"⚠️ [龍飛陣分析頁失敗] {exc}", severity="WARNING", component="analyst")
        h, err = {"docs": [], "scorecard": None}, "讀取失敗，請稍後再試。"
    if req.args.get("format") == "json":
        return jsonify({"status": "error" if err else "ok", **h})
    return build_analyst_page(h, day, err)


CHARTS_TITLE = "斐波那契回撤分析圖"                               # [R359] 使用者 10-29：分析圖改名
CHARTS_MARKETS = ("NQ", "ES", "SPX", "VIX", "VXN", "VVIX")     # [R359] 使用者 10-29：加番 NQ、ES、SPX、VIX；10-31 加 VXN、VVIX（龍飛陣每日分析圖）


def _charts_markets_section(doc):
    """[R359] 龍飛陣每日分析（ops/longfei/analyst/latest.json）入面 NQ／ES／SPX／VIX 嘅圖（含斐波那契），只放圖唔放文章。"""
    if not isinstance(doc, dict):
        return ""
    charts = doc.get("charts") or {}
    # [R362] 龍飛陣 R361 起分析附圖 4h 唔再劃回撤位，另出 charts_fib（<市場>_4h_fib.png）；有就用佢＋日線，冇就退返 charts
    fib = doc.get("charts_fib") or {}
    sel = {}
    for m in CHARTS_MARKETS:
        if fib.get(m):   # R361b 起 charts_fib 有 4h＋1d 兩張；只得 4h 就配 charts 嘅日線
            f = list(fib[m])[:2]
            sel[m] = f if any(str(p).endswith("_1d_fib.png") for p in f) else \
                f[:1] + [p for p in (charts.get(m) or []) if str(p).endswith("_1d.png")][:1]
        elif charts.get(m):
            sel[m] = charts[m]
    imgs = _analyst_imgs({"charts": sel})
    if not imgs:
        return ""
    when = esc(doc.get("date") or "")
    return (f"<div class='section'><h2>🐉 龍飛陣 美股指數・波動率（VIX／VXN／VVIX）</h2>"
            f"<p class='muted' style='font-size:13px'>龍飛陣每日分析附圖（斐波那契回撤、均線）{('　日期：' + when) if when else ''}；"
            f"文章見 <a href='?view=analyst'>龍飛陣分析 →</a></p>{imgs}</div>")


def build_charts_page(items, err=None, analyst="", markets=""):
    nav = page_nav("charts")
    head = f"<div class='nav'><div class='brand'><h1 class='page-title'>📐 {CHARTS_TITLE}</h1></div>{nav}</div>"
    intro = ""                                                     # [R263] 使用者 10-25：移除頁頂說明
    # [R358] 使用者 10-29：分析文章只喺 ?view=analyst 顯示，呢度留一條連結，唔再重覆
    intro += analyst or ("<div class='section'><p>📝 龍飛陣每日分析文章同評分卡："
                         "<a href='?view=analyst'>龍飛陣分析 →</a></p></div>")
    if err:
        return html_page(CHARTS_TITLE, head + intro + f"<div class='section'>{esc(err)}</div>" + markets)
    if not items and not markets:
        return html_page(CHARTS_TITLE, head + intro + "<div class='section'><p class='muted'>暫時未有分析圖。</p></div>")
    body = ""
    for it in items:
        b64 = upd = None
        try:
            b64, upd = _chart_png(it["png"]) if it.get("png") else (None, None)
        except Exception as exc:
            log_event(f"⚠️ [分析圖讀取失敗] {it.get('id')}: {exc}", severity="WARNING", component="charts")
        img = (f"<img alt='{esc(it.get('title'))}' style='width:100%;height:auto;border-radius:6px' "
               f"src='data:image/png;base64,{b64}'>" if b64 else "<p class='muted'>圖暫時讀取唔到。</p>")
        # [R363] 使用者 10-30：回撤位表唔要（數字已用白色標喺圖上）；每張圖隔離寫最新更新時間
        upd_txt = it.get("updated_hkt") or (upd and f"{upd}")
        body += (f"<div class='section'><h2>{esc(it.get('team') or '')} {esc(it.get('title'))}</h2>"
                 f"<p class='muted' style='font-size:13px'>{esc(it.get('desc') or '')}</p>"
                 f"{_chart_upd_html(upd_txt)}{img}</div>")
    return html_page(CHARTS_TITLE, head + intro + body + markets, "<meta http-equiv='refresh' content='900'>")


def handle_charts_get(req):
    try:
        items, err = charts_data(), None
    except Exception as exc:
        log_event(f"⚠️ [分析圖頁失敗] {exc}", severity="WARNING", component="charts")
        items, err = [], "讀取失敗，請稍後再試。"
    if req.args.get("format") == "json":
        return jsonify({"status": "error" if err else "ok", "items": items})
    try:
        markets = _charts_markets_section(gcs_read_json(ANALYST_PREFIX + "latest.json", None))
    except Exception as exc:
        log_event(f"⚠️ [分析圖 NQ/ES/SPX/VIX 讀取失敗] {exc}", severity="WARNING", component="charts")
        markets = ""
    return build_charts_page(items, err, markets=markets)          # [R358] 分析文章搬走，見 ?view=analyst


def _lf_rulesim_section():
    """[R295] 使用者 10-26「模擬唔再用 api call，改為即日回測」：讀 GCS longfei/rulesim/summary.json（Actions longfei_rulesim.yml 每日 08:35 HKT 寫）。"""
    try:
        sm = gcs_read_json("longfei/rulesim/summary.json", None)
    except Exception:  # noqa: BLE001
        sm = None
    title = "<h2>即日回測</h2>"                                                     # [R388] 使用者 11-18 改字
    note = ("<p class='muted'>每日收市後用當日 1 分鐘 K 線，按教學簿規則機械版回測："
            "開市區間突破、只順日線方向、尾段唔追、1R 後移動止蝕、收市平倉、扣成本。量度嘅係規則</p>")
    if not sm or not (sm.get("all") or {}).get("n"):
        return f"<div class='section' id='lf-rulesim'>{title}{note}<p class='muted'>未有回測成交。</p></div>"

    def fmt(v, f="{:+.3f}"):
        return "—" if v is None else f.format(v)

    def row(name, st):
        return (f"<tr><td>{esc(name)}</td><td>{st.get('n', 0)}</td><td>{st.get('days', 0)}</td>"
                f"<td>{fmt(st.get('win'), '{:.0%}')}</td><td>{fmt(st.get('avg_r'))}R</td><td>{fmt(st.get('pf'), '{:.2f}')}</td>"
                f"<td>{fmt(st.get('t'), '{:.2f}')}</td><td>{fmt(st.get('hkd'), '{:+,.0f}')}</td>"
                f"<td>{fmt(st.get('max_dd_hkd'), '{:,.0f}')}</td></tr>")
    rows = row("全部", sm["all"]) + "".join(row(p, st) for p, st in sorted(
        (sm.get("by_product") or {}).items(), key=lambda kv: -(kv[1].get("hkd") or 0)))
    tbl = ("<div style='overflow-x:auto'><table><tr><th>產品</th><th>筆數</th><th>日數</th><th>勝率</th><th>每筆平均</th>"
           "<th>獲利因子</th><th>t 值</th><th>合計 HK$</th><th>最大回撤 HK$</th></tr>" + rows + "</table></div>")
    rec = "".join(f"<tr><td>{esc(x['date'])}</td><td>{esc(x['product'])}</td><td>{'好' if x['side'] > 0 else '淡'}</td>"
                  f"<td>{esc(x['entry_t'])}</td><td>{x['entry']:g}</td><td>{x['exit']:g}</td><td>{esc(x['exit_reason'])}</td>"
                  f"<td>{x['r']:+.2f}R</td><td>{x['hkd']:+,.0f}</td></tr>" for x in list(reversed(sm.get("recent") or []))[:15])
    recent = ("<h3>最近成交</h3><div style='overflow-x:auto'><table><tr><th>日期</th><th>產品</th><th>方向</th><th>入場</th>"
              "<th>入場價</th><th>出場價</th><th>出場</th><th>R</th><th>HK$</th></tr>" + rec + "</table></div>")
    foot = (f"<p class='muted' style='font-size:13px'>規則版本 {esc(sm.get('rules') or '')}；更新 {esc(sm.get('updated_utc') or '')}（UTC）。"
            "HK$：HSI 按 1 張大期、美股按名義 US$100,000 計。</p>")
    return f"<div class='section' id='lf-rulesim'>{title}{note}{tbl}{recent}{foot}</div>"


_LF_TGT_HKD_PER_PT = {"ES": 5 * 7.8, "NQ": 2 * 7.8, "HSI": 10}   # MES US$5、MNQ US$2、MHI HK$10 一點；美元按 7.8 折


def _lf_tsm_section():
    """使用者 11-19：「每星期用 TSM 動力預測長線升定跌」。讀 GCS longfei/tsm_weekly.json（Actions longfei_tsm_weekly.yml 星期六 08:30）。"""
    try:
        doc = gcs_read_json("longfei/tsm_weekly.json", None)
    except Exception:  # noqa: BLE001
        doc = None
    title = "<h2>🧭 長線方向（TSM 12 個月動能，每星期六更新）</h2>"
    if not doc or not doc.get("current"):
        return f"<div class='section' id='lf-tsm'>{title}<p class='muted'>未有數據。</p></div>"
    pc = lambda v: "—" if v is None else f"{v:+.1%}"  # noqa: E731
    pp = lambda v: "—" if v is None else f"{v:.0%}"  # noqa: E731
    rows = ""
    for m, v in doc["current"].items():
        r, a = v.get("ret", {}), (v.get("acc") or {}).get("13w", {})
        up = v.get("signal") == "up"
        rows += (f"<tr><td>{esc(v.get('name') or m)}</td><td style='color:{'#15803d' if up else '#dc2626'};font-weight:700'>{'⬆ 長線向上' if up else '⬇ 長線向下'}</td>"
                 f"<td>{pc(r.get('12m'))}</td><td>{pc(r.get('6m'))}</td><td>{pc(r.get('3m'))}</td><td>{pc(r.get('1m'))}</td>"
                 f"<td>{pp(a.get('crash_when_up'))}／{pp(a.get('crash_when_down'))}</td><td>{esc(v.get('date') or '')}</td></tr>")
    frow = ""
    for m, v in doc["current"].items():
        nw, fd = v.get("now") or {}, (v.get("flip") or {}).get("down")
        up = v.get("signal") == "up"
        nxt = (nw.get("flip_price_next") or [{}])[0].get("price")
        cur_txt = (f"{'⬆' if up else '⬇'} 由 {esc(nw.get('since') or '—')} 起，第 {nw.get('weeks', '—')} 個星期（期間 {pc(nw.get('move_since'))}）"
                   + (f"；下星期收市低過 {nxt:,.0f} 就會轉 ⬇" if up and nxt else (f"；下星期收市高過 {nxt:,.0f} 就會轉 ⬆" if nxt else "")))
        hist_txt = ("—" if not fd else
                    f"{fd['n']} 次；最低位通常喺第 {fd['trough_med']} 個星期（一半喺第 {fd['trough_q1']}–{fd['trough_q3']} 星期）；"
                    f"26 星期內平均最大跌幅 {pc(fd.get('worst_avg'))}；第 4／13／26 星期平均 {pc(fd['avg'][3])}／{pc(fd['avg'][12])}／{pc(fd['avg'][25])}")
        frow += f"<tr><td>{esc(v.get('name') or m)}</td><td>{cur_txt}</td><td>{hist_txt}</td></tr>"
    flip_html = ("<h3>⏱ 由出信號開始，預計邊個星期跌</h3><div style='overflow-x:auto'><table><tr><th>市場</th><th>而家個信號</th>"
                 "<th>歷史上轉 ⬇ 之後（2000 年起）</th></tr>" + frow + "</table></div>"
                 "<p class='muted' style='font-size:13px'>12 個月信號轉 ⬇ 嗰陣，通常已經跌咗一段；之後最低位多數喺頭幾個星期出現，但範圍好闊，"
                 "而且 ES、NQ 轉 ⬇ 之後平均仲係升（好多次係假轉向，幾個星期後又轉返 ⬆）。所以只可以講「頭 2–3 個月風險最高」，"
                 "估唔到準確邊個星期跌。轉向價＝一年前嗰日收市價。</p>")
    hist = doc.get("history") or []
    hrow = "".join(f"<tr><td>{esc(h.get('date') or '')}</td>" + "".join(
        f"<td>{'⬆' if (h.get(m) or {}).get('signal') == 'up' else '⬇'} {pc((h.get(m) or {}).get('ret12'))}</td>" for m in ("ES", "NQ", "HSI")) + "</tr>"
        for h in reversed(hist[-26:]))
    return (f"<div class='section' id='lf-tsm'>{title}"
            "<p class='muted'>規則：過去 12 個月升＝長線向上，跌＝長線向下（同 TSM 真倉規則一樣用 12 個月，真倉只喺月尾決定）。"
            "2000 年起每星期抽樣：12 個月向下時，之後 13 個星期跌超過 10% 嘅機會係向上時嘅 3–4 倍（ES 15% 對 4%、NQ 21% 對 5%），"
            "但平均報酬仍然係正，所以「向下」係「風險高、唔好重倉做好」，唔係「一定跌」。HSI 分別細啲（17% 對 12%）。只係預測，唔落單。</p>"
            "<div style='overflow-x:auto'><table><tr><th>市場</th><th>長線方向</th><th>12 個月</th><th>6 個月</th><th>3 個月</th><th>1 個月</th>"
            "<th>之後 13 星期跌超 10% 機會（向上時／向下時）</th><th>數據日</th></tr>" + rows + "</table></div>"
            + flip_html +
            "<h3>每週紀錄</h3><div class='lf-scroll'><table><tr><th>日期</th><th>ES</th><th>NQ</th><th>HSI</th></tr>"
            + (hrow or "<tr><td colspan='4' class='muted'>未有</td></tr>") + "</table></div>"
            f"<p class='muted' style='font-size:13px'>更新 {esc(doc.get('updated_hkt') or '')}（香港時間）。</p></div>")


def _lf_targets_section():
    """[IDEAS #2046] 使用者 11-18：「將 23 隻美股嘅模擬倉從網頁剔除，變為目標價轉向測試模擬，重新再計過」。
    讀 GCS longfei/forward/analyst_targets.json（Actions longfei_rulesim.yml 每日幾次跑 research/longfei_forward/analyst_targets.py）。"""
    try:
        sm = gcs_read_json("longfei/forward/analyst_targets.json", None)
    except Exception:  # noqa: BLE001
        sm = None
    title = "<h2>🧪 模擬倉：專欄目標價當入市位（紙上前向）</h2>"
    note = ("<p class='muted'>專欄文章寫嘅 ES、NQ 預測目標、支持、阻力位（冇發佈時間就當嗰日 23:59 先掛單；有條件嘅要條件成立先掛），當紙上限價入市位："
            "目標價高過當時價就做淡（反彈到位沽）、低過就做好（跌到位買）；掛 5 個交易日；止蝕＝目標價外 1 個日線 ATR、止賺 1.5R、最長揸 5 日；"
            "ES→MES、NQ→MNQ 各 1 張，扣富途收費加滑價；淨賺美元按 7.8 折港元。規則預先寫死（IDEAS #2046），11-19 起重新計，唔落真單。</p>")
    if not sm:
        return f"<div class='section' id='lf-targets'>{title}{note}<p class='muted'>未有數據。</p></div>"
    rows = [r for r in (sm.get("rows") or []) if r.get("status") != "skip"]   # 離價太近（< 0.1 ATR）嘅唔計
    tom = [r for r in rows if r.get("src") == "hsi_tom"]       # IDEAS #2050 HSI 月頭第 1 日日市
    rvol = [r for r in rows if r.get("src") == "hsi_rvol"]     # IDEAS #2053（#11095）恒指開市成交量訊號
    brk = [r for r in rows if r.get("src") == "hsi_brk"]       # IDEAS #2051 HSI 穿位追（使用者 11-18 豁免第 4 步）
    rows = [r for r in rows if r.get("mkt") in ("ES", "NQ")]   # 使用者 11-18：HSI 係 AI 自己加，剔走
    src = lambda r: r.get("src") or "ai"
    fwd = [r for r in rows if r.get("phase") == "forward"]
    back = [r for r in rows if r.get("phase") == "back"]

    def stat(rs):
        closed = [r for r in rs if r.get("status") == "closed"]
        xs = [r.get("net_r") or 0 for r in closed]
        n = len(xs)
        win = sum(1 for x in xs if x > 0) / n if n else None
        avg = sum(xs) / n if n else None
        gain, loss = sum(x for x in xs if x > 0), -sum(x for x in xs if x < 0)
        pf = gain / loss if loss else None
        sd = (sum((x - avg) ** 2 for x in xs) / (n - 1)) ** 0.5 if n > 2 else 0
        t = avg / (sd / n ** 0.5) if n > 2 and sd else None
        done = sum(1 for r in rs if r.get("status") in ("closed", "nofill", "open"))
        nofill = sum(1 for r in rs if r.get("status") == "nofill")
        return {"calls": len(rs), "closed": n, "open": sum(1 for r in rs if r.get("status") == "open"),
                "pending": sum(1 for r in rs if r.get("status") == "pending"), "nofill": nofill,
                "nofill_pct": nofill / done if done else None, "win": win, "avg": avg, "pf": pf, "t": t,
                "hkd": sum((r.get("net_pts") or 0) * _LF_TGT_HKD_PER_PT.get(r.get("mkt"), 0) for r in closed)}

    def fmt(v, f):
        return "—" if v is None else f.format(v)

    def tr(name, st):
        return (f"<tr><td>{esc(name)}</td><td>{st['calls']}</td><td>{st['closed']}</td><td>{st['open']}</td><td>{st['pending']}</td>"
                f"<td>{fmt(st['nofill_pct'], '{:.0%}')}</td><td>{fmt(st['win'], '{:.0%}')}</td><td>{fmt(st['avg'], '{:+.2f}')}R</td>"
                f"<td>{fmt(st['pf'], '{:.2f}')}</td><td>{fmt(st['t'], '{:.2f}')}</td><td>{st['hkd']:+,.0f}</td></tr>")
    body = ""
    for sk, sn in (("user", "✍️ 專欄"),):           # 使用者 11-18：網頁唔要 AI 專欄，得專欄（使用者自己文章）
        f = [r for r in fwd if src(r) == sk]
        body += tr(f"{sn}・全部", stat(f)) + "".join(tr(f"{sn}・{m}（{p}）", stat([r for r in f if r.get("mkt") == m]))
                                                 for m, p in (("ES", "MES"), ("NQ", "MNQ")))
    body += tr("回溯參考（10-30→11-18，唔計入判準）", stat([r for r in back if src(r) == "user"]))
    tbl = ("<div style='overflow-x:auto'><table><tr><th>市場</th><th>目標數</th><th>已平</th><th>持倉</th><th>掛緊</th>"
           "<th>冇成交</th><th>勝率</th><th>每筆平均</th><th>獲利因子</th><th>t 值</th><th>淨賺（港元）</th></tr>" + body + "</table></div>")
    judge = ("<p><b>判準</b>：前向滿 30 筆成交，扣成本後每筆平均 &gt; 0R 而且 t ≥ 2.5，先交使用者決定；之後要過 IDEAS 規則 8 關卡先可以上真倉。"
             f" 而家：已平 {stat([r for r in fwd if src(r) == 'user'])['closed']}／30。</p>")
    show = [r for r in fwd if src(r) == "user" and r.get("status") in ("closed", "open", "pending", "nofill")][-15:]
    st_name = {"closed": "已平", "open": "持倉中", "pending": "掛緊", "nofill": "冇成交"}
    rec = "".join(f"<tr><td>{esc(r.get('date') or '')}</td><td>{esc(r.get('prod') or '')}</td><td>{'好' if r.get('side', 0) > 0 else '淡'}</td>"
                  f"<td>{r.get('level', 0):g}</td><td>{esc(st_name.get(r.get('status'), ''))}</td>"
                  f"<td>{esc(r.get('why_exit') or '')}</td><td>{fmt(r.get('net_r'), '{:+.2f}')}R</td></tr>" for r in reversed(show))
    recent = ("<h3>最近目標價</h3><div style='overflow-x:auto'><table><tr><th>日期</th><th>產品</th><th>方向</th><th>目標價</th>"
              "<th>狀態</th><th>出場</th><th>淨 R</th></tr>" + (rec or "<tr><td colspan='7' class='muted'>11-19 起先有</td></tr>") + "</table></div>")
    tc = [r for r in tom if r.get("status") == "closed"]
    tpts = [r.get("net_pts") or 0 for r in tc]
    trow = "".join(f"<tr><td>{esc(r.get('date') or '')}</td><td>{r.get('fill', 0):,.0f}</td>"
                   f"<td>{'—' if r.get('status') != 'closed' else format(r.get('exit') or 0, ',.0f')}</td>"
                   f"<td>{'持倉中' if r.get('status') != 'closed' else format((r.get('net_pts') or 0) * 10, '+,.0f')}</td></tr>" for r in reversed(tom[-12:]))
    tom_html = ("<h3>🐉 HSI 月頭第 1 日日市做好（IDEAS #2050，12-01 起）</h3>"
                "<p class='muted'>每月第 1 個交易日 09:15 開市買 1 張 MHI、16:30 收市平，冇止蝕，扣 4.12 點。回測未過關（t 1.18），只係觀察級；每月 1 筆。"
                "HSI 入市位方法 #2048（擺動位反手、順勢回撤）同 #2049（穿位追 1.5R）回測都唔過，冇放上嚟。</p>"
                f"<p>已平 {len(tc)} 筆、勝率 {fmt(sum(x > 0 for x in tpts) / len(tpts) if tpts else None, '{:.0%}')}、合計 HK${sum(tpts) * 10:+,.0f}</p>"
                "<div style='overflow-x:auto'><table><tr><th>日期</th><th>開市買</th><th>收市平</th><th>淨賺（港元）</th></tr>"
                + (trow or "<tr><td colspan='4' class='muted'>12-01 起先有</td></tr>") + "</table></div>")
    bst = stat(brk)
    st_b = {"closed": "已平", "open": "持倉中", "pending": "掛緊"}
    brow = "".join(f"<tr><td>{esc(r.get('date') or '')}</td><td>{'買（升穿）' if r.get('side', 0) > 0 else '沽（跌穿）'}</td><td>{r.get('level', 0):,.0f}</td>"
                   f"<td>{esc(st_b.get(r.get('status'), ''))}</td><td>{esc(r.get('why_exit') or '')}</td>"
                   f"<td>{fmt(r.get('net_r'), '{:+.2f}')}R</td><td>{'—' if r.get('net_pts') is None else format(r['net_pts'] * 10, '+,.0f')}</td></tr>"
                   for r in reversed(brk[-12:]))
    brk_html = ("<h3>🐉 HSI 穿位追（IDEAS #2051，11-19 起）</h3>"
                "<p class='muted'>日線最近擺動高位升穿就買、擺動低位跌穿就沽，1 張 MHI；止蝕＝位另一邊 1.5 個 ATR、止賺＝0.5 個 ATR、最長 5 日，扣 4.12 點。"
                "22 年回測 555 筆、勝率 68%、+0.05R、t 1.85，近 12 個月蝕；未過規則 8 第 4 步，使用者 11-18 豁免先做紙上前向。"
                "每次止蝕約 HK$5,000–6,000、止賺約 HK$2,000。</p>"
                f"<p>已平 {bst['closed']} 筆、勝率 {fmt(bst['win'], '{:.0%}')}、每筆平均 {fmt(bst['avg'], '{:+.2f}')}R、合計 HK${sum((r.get('net_pts') or 0) for r in brk if r.get('status') == 'closed') * 10:+,.0f}</p>"
                "<div style='overflow-x:auto'><table><tr><th>日期</th><th>方向</th><th>突破位</th><th>狀態</th><th>出場</th><th>淨 R</th><th>淨賺（港元）</th></tr>"
                + (brow or "<tr><td colspan='7' class='muted'>11-19 起先有</td></tr>") + "</table></div>")
    vc = [r for r in rvol if r.get("status") == "closed"]
    vp = [r.get("net_pts") or 0 for r in vc]
    vrow = "".join(f"<tr><td>{esc(r.get('date') or '')}</td><td>{r.get('rvol', 0):.1f} 倍</td><td>{'買' if r.get('side', 0) > 0 else '沽'}</td>"
                   f"<td>{r.get('fill', 0):,.0f}</td><td>{r.get('stop', 0):,.0f}</td>"
                   f"<td>{'持倉中' if r.get('status') != 'closed' else esc(r.get('why_exit') or '') + ' ' + format(r.get('exit') or 0, ',.0f')}</td>"
                   f"<td>{'—' if r.get('net_pts') is None else format(r['net_pts'] * 10, '+,.0f')}</td></tr>" for r in reversed(rvol[-12:]))
    rvol_html = ("<h3>🐉 HSI 開市成交量訊號（IDEAS #2053／#11095，11-19 起）</h3>"
                 "<p class='muted'>日市開市 5 分鐘（09:15–09:20）成交量 ≥ 之前 14 日平均 2 倍先做：跟開市 5 分鐘方向，開市 K 收市價入、另一端止蝕、16:30 收市平，1 張 MHI，扣 4.12 點。"
                 "研究回測 8 年 39 筆、+0.14R、t 1.21，唔合格（觀察級）；每年大約 5–10 次。判準：滿 10 筆每筆淨 &gt; 0 先報總指揮。</p>"
                 f"<p>已平 {len(vc)} 筆、勝率 {fmt(sum(x > 0 for x in vp) / len(vp) if vp else None, '{:.0%}')}、每筆平均 {fmt(sum(vp) / len(vp) if vp else None, '{:+.1f}')} 點、合計 HK${sum(vp) * 10:+,.0f}</p>"
                 "<div style='overflow-x:auto'><table><tr><th>日期</th><th>成交量倍數</th><th>方向</th><th>入場</th><th>止蝕</th><th>出場</th><th>淨賺（港元）</th></tr>"
                 + (vrow or "<tr><td colspan='7' class='muted'>11-19 起，未有訊號</td></tr>") + "</table></div>")
    foot = f"<p class='muted' style='font-size:13px'>更新 {esc(sm.get('updated_hkt') or '')}（香港時間）。紙上模擬，唔係真金白銀交易。</p>"
    return f"<div class='section' id='lf-targets'>{title}{note}{tbl}{judge}{recent}{brk_html}{rvol_html}{tom_html}{foot}</div>"


def build_longfei_page(data):
    nav = page_nav("longfei")
    head = f"<div class='nav'><div class='brand'><h1 class='page-title'>🐉 龍飛陣・期貨 自動交易</h1></div>{nav}</div>"
    # [IDEAS #2018] 使用者 11-09：網頁開頭用白話講龍飛陣核心策略（12 個月時間序列動量），俾投資人睇
    core = ("<div class='section'><h2>🎯 核心策略：時間序列動量</h2>"
            "<p><b>一句講晒：</b>過去一年升緊嘅市，就跟住做好；過去一年跌緊嘅市，就企埋一邊唔入市。</p>"
            "<p><b>點解得：</b>學術研究（Moskowitz、Ooi、Pedersen 2012）發現股指有慣性——過去一年升緊嘅市，之後一個月繼續升嘅機會較大。"
            "呢個方法最大嘅作用係幫你避開大熊市：例如 2008 年同 2022 年，指數過去 12 個月報酬轉咗負數，程式就唔入市，避開最傷嘅一段跌市。</p>"
            "<p><b>點做：</b>每個月最後一個交易日收市，計納指（MNQ）同標普（MES）過去 12 個月升咗定跌咗。"
            "升 → 下個月揸 1 張好倉；跌 → 下個月空手。每個月只決定一次，唔使日日睇市。</p>"
            "<p><b>要預期嘅缺點：</b>由升市轉跌市嘅頭一兩個月通常會蝕——因為要等 12 個月報酬真正轉負先會離場，反應比較慢。"
            "所以每張單另外掛咗 −12% 後備止蝕，防突然大跌。升市入面嘅回調亦會照揸，唔係短炒。</p>"
            "<p><b>點解唔沽空：</b>測過「跌市就沽 1 張」嘅雙向版（IDEAS #2033）：2015 年起沽空嗰啲月份每個參數都蝕錢"
            "（股指長期向上、熊市反彈又急），雙向版成績全部差過只做好，所以跌市只係空手，唔沽空。</p>"
            "<p class='muted' style='font-size:13px'>回測（2015 年起）：納指每月平均 +0.46R、t 3.24；標普 +0.40R、t 2.50；用 3、6、12 個月計都合格。"
            "R＝入場時 2 倍平均每日波幅。過往成績唔代表將來回報。</p></div>")
    intro = ("<div class='section'><p>龍飛陣而家只做 <b>MHI 小型恒指期貨即月真倉</b>：AI 每 5 分鐘按教學簿判斷，程式負責落單同硬性風控"
             "（止蝕最少 120 點、日蝕上限、富途伺服器後備止蝕、最多揸 3 日）。模擬倉 11-19 起改為「分析專欄目標價當入市位」紙上前向測試；"
             "23 隻美股模擬倉已經停止顯示（使用者 11-18）。</p></div>")
    if data.get("status") != "ok":
        return html_page("龍飛陣", head + core + intro + f"<div class='section'>{esc(data.get('message') or '暫時讀取失敗，請稍後再試。')}</div>")
    real = {p: v for p, v in (data.get("real") or {}).items() if p in LONGFEI_PAGE_REAL}   # 使用者 11-18：美股（QQQ／SPY 10-19）真倉歷史都唔顯示，只留 MHI；GCS 數據保留
    total_real = longfei_metrics([t for v in real.values() for t in v["trades"]], "pnl_hkd_gross")
    body = (_lf_group(real, total_real, True) if real else
            "<div class='section'><h2>💰 真倉</h2><p class='muted'>未開始真倉。</p></div>")
    body = _lf_tsm_section() + body                     # 使用者 11-19：每星期 TSM 長線方向
    body += _lf_targets_section()                       # [IDEAS #2046] 使用者 11-18：模擬倉改為目標價前向；23 隻美股模擬唔再顯示
    foot = ("<p class='muted' style='font-size:13px'>模擬倉成績唔係真金白銀交易；過往成績亦唔代表將來回報。"
            "舊 AI 模擬倉（10-26 前）、即日回測（R295）同 10-19 美股真倉紀錄 11-18 起唔再顯示，數據仍然留喺 GCS。</p>")
    jump = ("<div class='section' style='padding:12px 18px'>跳去："
            + ("<a href='#lf-real-top'>💰 真倉</a>　｜　" if real else "")
            + "<a href='#lf-tsm'>🧭 長線方向</a>　｜　<a href='#lf-targets'>🧪 模擬倉（目標價前向）</a></div>")
    return html_page("龍飛陣", head + core + intro + jump + body + foot,
                     "<meta http-equiv='refresh' content='300'><style>" + LONGFEI_CSS + "</style>")


def handle_longfei_get(req):
    try:
        data = longfei_data()
    except Exception as exc:
        log_event(f"⚠️ [龍飛陣頁失敗] {exc}", severity="WARNING", component="longfei")
        data = {"status": "error", "message": "讀取失敗，請稍後再試。"}
    if req.args.get("format") == "json":
        strip = lambda g: {p: {k: v for k, v in d.items() if k != "decisions"} for p, d in g.items()}
        out = data if data.get("status") != "ok" else {
            "status": "ok", "total_hkd": data["total_hkd"], "products": strip(data["products"]),
            "total_real_hkd": data["total_real_hkd"], "real": strip(data["real"])}
        return _json_response(out, 200 if data.get("status") == "ok" else 503)
    return build_longfei_page(data)


# =============================================================================
# [R165] 📈 HTF 每日掛單頁（?view=htf；&format=json）＋策略總表四行：鳥翔分支（claude/stock-research-k9nzau）每個交易日
# 17:13 HKT 跑 GitHub Actions，約 18:05 前把 analysis/htf_daily/ 結果 commit 入該分支；本頁只讀該分支（公開 raw），
# 唔重算訊號、唔落單。記憶體快取 30 分鐘、GCS htf/ 後備；讀唔到就用上次成功版本並標明。
# =============================================================================
HTF_RAW_BASE = os.environ.get(
    "HTF_RAW_BASE", "https://raw.githubusercontent.com/ai93560137/20260918/claude/stock-research-k9nzau/analysis/htf_daily").rstrip("/")
HTF_MARKETS = (("hk", "港股", "HKD"), ("tw", "台股", "TWD"), ("jp", "日股", "JPY"), ("us", "美股", "USD"))
HTF_FIT_T = {"hk": 3.58, "tw": 3.35, "jp": 2.57, "us": 1.48}      # 全期擬合 alpha t（research/htf_curvefit/<市場>.json）
HTF_TRAIL = {"ma10": "10 日線", "ma20": "20 日線", "ma50": "50 日線"}
HTF_CACHE_SEC = 1800
HTF_STOP_DD = "−33%"
_htf_cache = {}                                                   # 檔名 → {"ts", "text", "stale"}


def _htf_get(name, key=None):
    """單一檔案：GitHub raw → 記憶體快取 → 上次成功版本 → GCS 後備。回傳 (text, stale) 或 (None, True)。"""
    key = key or name
    now = now_ts()
    c = _htf_cache.get(key)
    if c and now - c["ts"] < HTF_CACHE_SEC and c.get("text") is not None:
        return c["text"], c.get("stale", False)
    text = None
    try:
        r = requests.get(f"{HTF_RAW_BASE}/{name}", timeout=8, headers={"Cache-Control": "no-cache"})
        if r.ok and r.text.strip():
            text = r.text
            try:
                gcs_write_text(f"htf/{key}", text)
            except Exception as exc:                              # 後備寫唔入唔影響顯示
                print(f"⚠️ [HTF 後備寫入失敗] {key} {exc}", flush=True)
    except Exception as exc:
        print(f"⚠️ [HTF 抓取失敗] {name} {exc}", flush=True)
    if text is not None:
        _htf_cache[key] = {"ts": now, "text": text, "stale": False}
        return text, False
    if c and c.get("text") is not None:                           # 上次成功版本
        _htf_cache[key] = {**c, "ts": now, "stale": True}
        return c["text"], True
    try:
        fb = gcs_read_text(f"htf/{key}")
    except Exception:
        fb = None
    if isinstance(fb, str) and fb.strip():
        _htf_cache[key] = {"ts": now, "text": fb, "stale": True}
        return fb, True
    return None, True


def _htf_csv(text):
    if not text or text.strip().startswith("（無）"):
        return []
    return list(csv.DictReader(io.StringIO(text)))


def _htf_latest(mk):
    text, stale = _htf_get(f"{mk}_latest.json")
    if not text:
        return None, stale
    try:
        d = json.loads(text)
        return (d if isinstance(d, dict) and d.get("date") else None), stale
    except ValueError:
        return None, stale


def htf_summary():
    """策略總表用：四個市場嘅 n_open／n_orders／date（只抓 4 個小 JSON）。"""
    out = {}
    for mk, zh, cur in HTF_MARKETS:
        d, stale = _htf_latest(mk)
        out[mk] = None if d is None else {"date": d.get("date"), "n_open": int(to_float(d.get("n_open")) or 0),
                                          "n_orders": int(to_float(d.get("n_orders")) or 0), "stale": stale}
    return out


def _htf_price_nd(v):
    return 0 if v >= 1000 else (1 if v >= 100 else (2 if v >= 10 else 3))


def _htf_spec(c):
    try:
        return (f"旗桿 ≥ {float(c['g']):.0%}、旗面回落 ≤ {float(c['d']):.0%}、動能全市場前 {100 - int(c['mom_q'])}%、追價上限 {float(c['chase']):.0%}、"
                f"停損 {c['stop']} × ADR、" + ("不賣一半" if not c.get("partial") else f"第 {c['partial']} 日收市賣一半")
                + f"、收市破 {HTF_TRAIL.get(c.get('trail'), c.get('trail'))}翌日開市賣、最長 {c['hold']} 日")
    except (KeyError, TypeError, ValueError):
        return "—"


def htf_data():
    names_text, _ = _htf_get("names.json")
    try:
        names = json.loads(names_text) if names_text else {}
    except ValueError:
        names = {}
    markets, stale_any, dates = [], False, []
    for mk, zh, cur in HTF_MARKETS:
        d, stale = _htf_latest(mk)
        if d is None:
            markets.append({"key": mk, "name": zh, "ccy": cur, "ok": False, "stale": stale})
            stale_any = True
            continue
        date = str(d.get("date"))
        dates.append(date)
        c = d.get("params") if isinstance(d.get("params"), dict) else {}
        o_text, s1 = _htf_get(f"{mk}_orders_{date}.csv", key=f"{mk}_orders.csv")
        p_text, s2 = _htf_get(f"{mk}_positions.csv")
        c_text, s3 = _htf_get(f"{mk}_closed.csv")
        stale = stale or s1 or s2 or s3
        stale_any = stale_any or stale
        orders = []
        for r in _htf_csv(o_text):
            try:
                orders.append({"ticker": r["ticker"], "name": names.get(r["ticker"], ""), "close": float(r["close"]), "pivot": float(r["pivot"]),
                               "dist_pct": float(r["dist_pct"]), "max_open": float(r["max_open"]), "stop": float(r["stop_if_fill_at_pivot"]),
                               "adr": float(r["adr"]), "alloc_pct": float(r["alloc_pct"])})
            except (KeyError, TypeError, ValueError):
                continue
        orders.sort(key=lambda x: x["dist_pct"])
        positions = []
        for r in _htf_csv(p_text):
            try:
                a = str(r.get("action") or "")
                positions.append({"ticker": r["ticker"], "name": names.get(r["ticker"], ""), "entry_date": r.get("entry_date"), "fill": float(r["fill"]),
                                  "held_days": r.get("held_days"), "units": to_float(r.get("units")), "close": to_float(r.get("close")),
                                  "stop_tomorrow": to_float(r.get("stop_tomorrow")), "pnl_pct": to_float(r.get("pnl_pct")), "action": a,
                                  "action_kind": "sell" if a.startswith(("明天開市全數賣出", "明天收市全數賣出")) else ("half" if a.startswith("明天收市賣一半") else "hold")})
            except (KeyError, TypeError, ValueError):
                continue
        closed = []
        for r in _htf_csv(c_text):
            try:
                closed.append({"ticker": r["ticker"], "name": names.get(r["ticker"], ""), "entry_date": r.get("entry_date"),
                               "exit_date": r.get("exit_date"), "ret_gross": float(r["ret_gross"]), "exits": r.get("exits", "")})
            except (KeyError, TypeError, ValueError):
                continue
        rets = [x["ret_gross"] for x in closed]
        mkt_filter = bool(c.get("mkt"))
        markets.append({"key": mk, "name": zh, "ccy": cur, "ok": True, "stale": stale, "date": date,
                        "n_orders": len(orders), "n_open": len(positions), "n_closed": len(closed),
                        "mkt_filter": mkt_filter, "mkt_ok": bool(d.get("mkt_ok")), "fwd_start": d.get("fwd_start"),
                        "params": c, "spec": _htf_spec(c), "fit_t": HTF_FIT_T.get(mk),
                        "orders": orders, "positions": positions,
                        "closed": {"n": len(closed), "avg": (sum(rets) / len(rets)) if rets else None,
                                   "win": sum(1 for x in rets if x > 0), "recent": closed[-15:][::-1]}})
    if not dates:
        return {"status": "error", "message": "HTF 數據讀不到，也沒有上次成功的版本。"}
    return {"status": "ok", "latest_date": max(dates), "markets": markets, "stale": stale_any, "fetched_utc": fmt_utc()}


def build_htf_page(data):
    nav = page_nav("htf")
    head = f"<div class='nav'><div class='brand'><h1 class='page-title'>📈 鳥翔 HTF 每日掛單</h1></div>{nav}</div>"
    if data.get("status") != "ok":
        return html_page("HTF 每日掛單", head + f"<div class='section'>{esc(data.get('message') or '暫時讀取失敗，請稍後再試。')}</div>")
    f = lambda v, nd: "—" if v is None else f"{v:,.{nd}f}"
    pct = lambda v, nd=1, sign=True: "—" if v is None else (f"{v * 100:+.{nd}f}%" if sign else f"{v * 100:.{nd}f}%")
    tk = lambda t, n: f"<td><b>{esc(t)}</b>" + (f"<div class='muted' style='font-size:11px'>{esc(n)}</div>" if n else "") + "</td>"
    chips = "".join(
        f"<div class='card'><div class='card-title'>{esc(m['name'])}</div>"
        + (f"<div class='card-small'>掛單 {m['n_orders']}・持倉 {m['n_open']}・已平倉 {m['n_closed']}</div><div class='card-desc'>數據至 {esc(m['date'])}</div>"
           if m["ok"] else "<div class='card-small muted'>讀不到</div>") + "</div>" for m in data["markets"])
    warn = ("<div class='section' style='border-left:5px solid #dc3545'>⚠ 部分檔案暫時讀唔到最新，顯示上次成功版本。</div>" if data["stale"] else "")
    top = (f"<div class='section'><h2>HTF 每日掛單　{esc(data['latest_date'])}</h2>"
           "<p class='muted' style='font-size:13px'>HTF 高漲旗型（全期參數，曲線擬合版）紙上前向紀錄；每個交易日收市後由鳥翔分支更新（約 18:05 HKT 前）。"
           "掛單用買入停損單：明天盤中升穿觸發價才成交，開市已高於上限就取消。只係資訊，唔係落單指令。</p>"
           f"<div class='grid'>{chips}</div></div>")
    secs = ""
    for m in data["markets"]:
        if not m["ok"]:
            secs += f"<div class='section print-flow'><h2>{esc(m['name'])}</h2><p class='muted'>暫時讀唔到呢個市場嘅數據。</p></div>"
            continue
        if m["mkt_filter"]:
            pill = ("<span class='pos'>大市過濾 ✓ 可開新倉</span>" if m["mkt_ok"] else "<span class='neg'>大市過濾 ✗ 明天不開新倉</span>")
        else:
            pill = "<span class='muted'>不用大市過濾</span>"
        orow = "".join(
            "<tr>" + tk(o["ticker"], o["name"]) + f"<td>{f(o['close'], _htf_price_nd(o['pivot']))}</td><td><b>{f(o['pivot'], _htf_price_nd(o['pivot']))}</b></td>"
            f"<td>{pct(o['dist_pct'])}</td><td>{f(o['max_open'], _htf_price_nd(o['pivot']))}</td><td class='neg'>{f(o['stop'], _htf_price_nd(o['pivot']))}</td>"
            f"<td>{pct(o['adr'], 1, False)}</td><td>{pct(o['alloc_pct'], 0, False)}</td></tr>" for o in m["orders"])
        t_orders = ("<div class='scroll'><table class='print-flow'><thead><tr><th>代號</th><th>今天收市</th><th>觸發價（買入停損單）</th><th>距收市</th>"
                    "<th>開市高於此就取消</th><th>停損（若在觸發價成交）</th><th>ADR</th><th>資金</th></tr></thead><tbody>"
                    + orow + "</tbody></table></div>") if orow else "<p class='muted'>明天沒有掛單。</p>"
        prow = "".join(
            "<tr>" + tk(p["ticker"], p["name"]) + f"<td>{esc(str(p['entry_date'] or '—'))}</td><td>{f(p['fill'], _htf_price_nd(p['fill']))}</td>"
            f"<td>{esc(str(p['held_days'] or '—'))}</td><td>{'—' if p['units'] is None else format(p['units'], 'g')}</td><td>{f(p['close'], _htf_price_nd(p['fill']))}</td>"
            f"<td class='neg'>{f(p['stop_tomorrow'], _htf_price_nd(p['fill']))}</td><td class='{'pos' if (p['pnl_pct'] or 0) >= 0 else 'neg'}'>{pct(p['pnl_pct'])}</td>"
            f"<td><span style='padding:2px 8px; border-radius:10px; font-size:12px; background:"
            + {"sell": "#f8d7da; color:#842029", "half": "#fff3cd; color:#664d03", "hold": "#e9ecef; color:#495057"}[p["action_kind"]]
            + f"'>{esc(p['action'])}</span></td></tr>" for p in m["positions"])
        t_pos = ("<div class='scroll'><table class='print-flow'><thead><tr><th>代號</th><th>入場日</th><th>成交價</th><th>已持有（日）</th><th>剩餘份數</th>"
                 "<th>今天收市</th><th>明天停損</th><th>浮動</th><th>明天要做</th></tr></thead><tbody>" + prow + "</tbody></table></div>") if prow else "<p class='muted'>沒有持倉。</p>"
        cl = m["closed"]
        if cl["n"]:
            crow = "".join("<tr>" + tk(x["ticker"], x["name"]) + f"<td>{esc(str(x['entry_date'] or ''))}</td><td>{esc(str(x['exit_date'] or ''))}</td>"
                           f"<td class='{'pos' if x['ret_gross'] >= 0 else 'neg'}'>{pct(x['ret_gross'])}</td><td style='font-size:12px'>{esc(x['exits'])}</td></tr>"
                           for x in cl["recent"])
            t_closed = (f"<p class='muted' style='font-size:13px'>前向已平倉 {cl['n']} 筆，平均 {pct(cl['avg'])}（未扣成本），賺錢 {cl['win']} 筆。最近 15 筆：</p>"
                        "<div class='scroll'><table class='print-flow'><thead><tr><th>代號</th><th>入場</th><th>出場</th><th>回報</th><th>明細</th></tr></thead><tbody>"
                        + crow + "</tbody></table></div>")
        else:
            t_closed = f"<p class='muted'>前向紀錄由 {esc(str(m['fwd_start'] or '—'))} 起入場的交易算起，暫時未有平倉。</p>"
        fit = m["fit_t"]
        fit_txt = (f"全期擬合 alpha t {fit:.2f}" + ("（低於 1.5，屬孤峰）" if fit is not None and fit < 1.5 else "")) if fit is not None else ""
        secs += (f"<div class='section print-flow'><div class='print-keep'><h2>{esc(m['name'])}</h2>"
                 f"<p class='muted' style='font-size:13px'>數據至 {esc(m['date'])}（{esc(m['ccy'])}）　{pill}</p></div>"
                 f"<div class='print-keep'><h3 style='font-size:15px'>明日掛單（{m['n_orders']} 隻，按距離觸發價由近到遠）</h3></div>{t_orders}"
                 f"<div class='print-keep'><h3 style='font-size:15px; margin-top:16px'>持倉與明天動作（{m['n_open']} 筆）</h3></div>{t_pos}"
                 f"<div class='print-keep'><h3 style='font-size:15px; margin-top:16px'>前向已平倉</h3></div>{t_closed}"
                 f"<p class='muted' style='font-size:12px; margin-top:10px'>本市場參數：{esc(m['spec'])}。{esc(fit_txt)}</p></div>")
    rules = ("<div class='section'><h2>怎樣照做</h2><ol style='font-size:13.5px; line-height:1.7; margin:6px 0 0 20px'>"
             "<li>掛單：在觸發價掛買入停損單（stop order）。開市價已高於「開市高於此就取消」，當天不買。美股名單在香港時間傍晚出，當晚美股開市執行。</li>"
             "<li>成交後即設停損：成交價 −（停損倍數 × ADR）；表內停損按「剛好在觸發價成交」計，實際以成交價重算。</li>"
             "<li>資金：每筆 = 20% × 波幅權重（表內「資金」欄），四個市場合計曝險不超過 100%。</li>"
             "<li>持倉照「明天要做」：持有、收市賣一半（之後停損移到成本）、或翌日開市全數賣出。</li>"
             "<li>在富途開實倉前，先在預設分支 POSITIONS.md 登記（陣名「HTF」＋代號）並通知總指揮。</li></ol></div>")
    foot = (f"<p class='muted' style='font-size:12px'>參數由全期數據擬合選出（曲線擬合），未來表現大概率低於回測。證偽：前向 100 筆平均虧損，或回撤超過 {HTF_STOP_DD}，即停。不構成投資建議。"
            f"　讀取 {esc(data['fetched_utc'])} UTC・JSON：<a href='?view=htf&amp;format=json'>?view=htf&amp;format=json</a></p>")
    body = head + print_toolbar_html("📈 鳥翔 HTF 每日掛單") + warn + top + secs + rules + foot
    return html_page("HTF 每日掛單", body, head_extra=PRINT_CSS + "<script>setTimeout(function r(){if(window.__printing){setTimeout(r,600000)}else{location.reload()}},600000)</script>")


def handle_htf_get(req):
    try:
        data = htf_data()
    except Exception as exc:
        log_event(f"⚠️ [HTF 頁失敗] {exc}", severity="WARNING", component="htf")
        data = {"status": "error", "message": "讀取失敗，請稍後再試。"}
    if req.args.get("format") == "json":
        return _json_response(data, 200 if data.get("status") == "ok" else 503)
    return build_htf_page(data)


def strategies_data(now=None):
    """全部策略的現時持倉方向（side：1 多、-1 空、0 空手、None 不知道）。各來源讀不到就標 None，不影響其他列。"""
    rows = []

    def safe(fn):
        try:
            return fn()
        except (StorageError, KeyError, TypeError, ValueError) as exc:
            print(f"⚠️ [策略總表] {type(exc).__name__}: {str(exc)[:80]}", flush=True)
            return None

    # [R253] 黃金由天覆陣（zhuge-xau）負責：讀佢嘅 GCS xau/state.json（影子階段係紙上倉）
    xs = safe(lambda: gcs_read_json("xau/state.json", {})) or {}
    xp = xs.get("position") if isinstance(xs.get("position"), dict) else None
    rows.append({"key": "tianfu", "name": "天覆陣", "group": "紙上", "market": "黃金 XAUUSD（MT5 CFD）", "real": False,
                 "style": "AI 自動：Claude 每根 M1 收盤決策", "hold": "日內", "notify": "Telegram", "link": XAU_URL,
                 "pos": _sp(None if not xs else (0 if not xp else (1 if xp.get("side", 0) > 0 else -1)),
                            (xp or {}).get("lots") or 0,
                            "影子階段（紙上倉，唔落單）" if xs else "讀唔到天覆陣狀態", None)})

    paper_hk = safe(lambda: futu_paper_state(DIZAI_SYMBOL))
    sn = (paper_hk or {}).get("snake") or {}
    rows.append({"key": "snake_real", "name": "蛇蟠陣（八陣圖指令台）", "group": "真錢", "market": "恒指大期", "real": True,
                 "style": "順勢：3 日通道，觸價反手，永遠在場", "hold": "多日", "notify": "指令台", "link": "?view=bazhentu",
                 "pos": _sp(sn.get("pos") if paper_hk else None, sn.get("lots") or 1,
                            "訊號方向（你的實倉只記在指令台瀏覽器，這裏看不到）", sn.get("entry_time")), "signal_only": True})
    for sym, mk in ((DIZAI_SYMBOL, "恒指"), ("US.ES_FRONT", "ES")):
        st = paper_hk if sym == DIZAI_SYMBOL else safe(lambda: futu_paper_state("US.ES_FRONT"))
        for strat, cfg in PAPER_STRATS.items():
            if st is None:
                pos = _sp(None, 0, "紙上交易未開始")
            elif strat == "SNAKE":
                s_ = st.get("snake") or {}
                pos = _sp(s_.get("pos", 0), s_.get("lots") or 1, f"通道 {_dz_n(s_.get('upper'))}／{_dz_n(s_.get('lower'))}", s_.get("entry_time"))
            else:
                tr = (st.get("open") or {}).get(strat)
                pos = _sp(tr["side"], tr.get("lots") or 1, f"入場 {tr['entry_price']:,.0f}・止蝕 {tr['stop']:,.0f}・目標 {tr['target']:,.0f}",
                          tr.get("entry_time")) if tr else _sp(0, 0)
            rows.append({"key": f"fy_{strat}_{mk}", "name": f"風揚陣 {cfg['zh']}", "group": "紙上", "market": mk, "real": False,
                         "style": "順勢（跟蛇方向）", "hold": "多日", "notify": "Telegram（約 15 分鐘）",
                         "link": "?view=futu_range" if mk == "恒指" else "?view=es_range", "pos": pos})

    dz = safe(lambda: dizai_state(DIZAI_SYMBOL))
    for k, p in DIZAI_VARIANTS.items():
        v = ((dz or {}).get("variants") or {}).get(k) or {}
        ps = v.get("pos")
        rows.append({"key": f"dz_{k}", "name": p["name"], "group": "紙上", "market": "恒指", "real": False,
                     "style": "逆市：升跌 2% 後 RSI 反做，加倉" + ("（Nasdaq 篩選）" if p.get("nq") else "") + ("（60 分 RSI）" if p.get("tf") == 60 else ""),
                     "hold": "可多日", "notify": "Telegram（即時）" if k in DIZAI_NOTIFY else "網頁", "link": "?view=dizai",
                     "pos": _sp(None, 0, "前向測試未開始") if dz is None else
                     (_sp(ps["side"], ps["lots"], f"平均成本 {ps['avg']:,.0f}", ps.get("entry_tk")) if ps else _sp(0, 0))})
    for key, name, path, style, hold in (("heng", "地載・衡", dizai_heng_file(DIZAI_SYMBOL), "逆市：升跌 1–2% 後 RSI 反做，2% 災難止蝕", "通常一日內"),
                                         ("que", "地載・缺", dizai_que_file(DIZAI_SYMBOL), "順勢：開市跳空後反方向突破", "即日")):
        st = safe(lambda: gcs_read_json(path, {}))
        ps = (st or {}).get("pos") if isinstance(st, dict) else None
        started = isinstance(st, dict) and bool(st.get("version"))
        rows.append({"key": key, "name": name, "group": "紙上", "market": "恒指", "real": False, "style": style, "hold": hold,
                     "notify": "Telegram（即時）", "link": "?view=dizai",
                     "pos": _sp(None, 0, "前向測試未開始") if not started else
                     (_sp(ps["side"], ps.get("lots", 1), f"入場 {ps['entry']:,.0f}", ps.get("entry_tk")) if ps else _sp(0, 0))})

    st_t = safe(lambda: gcs_read_json(dizai_tupo_file(DIZAI_SYMBOL), {}))
    ps_t = (st_t or {}).get("pos") if isinstance(st_t, dict) else None
    rows.append({"key": "tupo", "name": "突破V", "group": "紙上", "market": "恒指", "real": False, "style": "順勢：開市突破，VHSI 偏高才做",
                 "hold": "即日", "notify": "Telegram（即時）", "link": "?view=dizai",
                 "pos": _sp(None, 0, "前向測試未開始") if not (isinstance(st_t, dict) and st_t.get("version")) else
                 (_sp(ps_t["side"], 1, f"入場 {ps_t['entry']:,.0f}", ps_t.get("entry_tk")) if ps_t else _sp(0, 0))})
    he = safe(lambda: dizai_he_data(DIZAI_SYMBOL))
    for hk, hv in (he or {}).items():
        net = hv["net_lots"]
        rows.append({"key": f"he_{hk}", "name": hv["name"], "group": "紙上", "market": "恒指（組合淨倉）", "real": False, "aggregate": True,
                     "style": "整體組合（各成份淨額）", "hold": "—", "notify": "網頁", "link": "?view=dizai",
                     "pos": _sp(1 if net > 0 else -1 if net < 0 else 0, abs(net), "＋".join(f"{p['zh']}×{p['w']}" for p in hv["parts"].values()))})
    htf = safe(htf_summary) or {}                                      # [R165] HTF 高漲旗型（港台日美），鳥翔分支每日更新
    for mk, zh, _cur in HTF_MARKETS:
        h = htf.get(mk)
        rows.append({"key": f"htf_{mk}", "name": f"HTF 高漲旗型（{zh}）", "group": "紙上", "market": zh, "real": False,
                     "style": "順勢：高漲旗型突破（買入停損單），只做多", "hold": "數日至 60 日（日股最長 252 日）",
                     "notify": "Telegram（每日收市後，文字＋PDF）", "link": "?view=htf",
                     "pos": _sp(None, 0, "讀不到 HTF 數據") if h is None else
                     _sp(1 if h["n_open"] > 0 else 0, h["n_open"], f"持倉 {h['n_open']} 筆・明日掛單 {h['n_orders']} 隻（數據至 {h['date']}）")})
    futu_real = safe(futu_real_view)                                 # [R151] 富途實倉按陣
    conflicts = []
    under = lambda r: "恒指" if r["market"].startswith("恒指") else r["market"]
    for mk in sorted({under(r) for r in rows}):
        longs = [r["name"] for r in rows if under(r) == mk and r["pos"]["side"] == 1 and not r.get("aggregate")]
        shorts = [r["name"] for r in rows if under(r) == mk and r["pos"]["side"] == -1 and not r.get("aggregate")]
        if longs and shorts:
            conflicts.append({"market": mk, "long": longs, "short": shorts,
                              "real": any(r["real"] for r in rows if under(r) == mk and r["pos"]["side"] in (1, -1))})
    return {"status": "ok", "updated_utc": fmt_utc(), "rows": rows, "conflicts": conflicts, "futu_real": futu_real,
            "summary": {"long": sum(1 for r in rows if r["pos"]["side"] == 1), "short": sum(1 for r in rows if r["pos"]["side"] == -1),
                        "flat": sum(1 for r in rows if r["pos"]["side"] == 0), "unknown": sum(1 for r in rows if r["pos"]["side"] is None)}}


# [R348] 📅 美國數據日曆（使用者 10-28「數據之前4小時不入市」，RISK_LADDER §6d）：讀 GCS ops/us_data_calendar.json
# （scripts/us_data_calendar.py，Cloud Scheduler 每 6 小時），喺策略總表顯示 UTC／倫敦／香港時間、倒數同封鎖狀態。
# 取代 R253 前舊 XAUUSD 頁嘅「ForexFactory 總經事件預警表」。只顯示，唔影響落單（封鎖由各陣真倉程式自己做）。
US_DATA_CALENDAR_FILE = "ops/us_data_calendar.json"
_US_DATA_CACHE = {"ts": 0.0, "doc": None}


def us_data_calendar_doc():
    now = time.time()
    if _US_DATA_CACHE["doc"] is not None and now - _US_DATA_CACHE["ts"] < 300:
        return _US_DATA_CACHE["doc"]
    try:
        doc = gcs_read_json(US_DATA_CALENDAR_FILE, None)
    except StorageError as exc:
        print(f"⚠️ [數據日曆] {exc}", flush=True)
        doc = None
    _US_DATA_CACHE.update(ts=now, doc=doc)
    return doc


def build_us_data_section(doc, now=None):
    now = now or datetime.now(UTC)
    if not doc:
        return ("<div class='section' style='border-left:5px solid #d97706'><h2>📅 美國數據日曆</h2>"
                "<p class='muted'>⚠️ 讀唔到 ops/us_data_calendar.json；各陣照常交易並會發 Telegram 提醒。</p></div>")
    hours = float(doc.get("block_hours") or 4)
    rows, seen = "", set()
    london = ZoneInfo("Europe/London")
    ff_times = {e.get("t") for e in doc.get("events") or [] if e.get("src") == "ff"}
    for e in doc.get("events") or []:
        if e.get("src") == "manual" and e.get("t") in ff_times:   # ForexFactory 已有同一時刻嘅就唔重複顯示手動嗰行
            continue
        try:
            t = datetime.fromisoformat(str(e["t"]).replace("Z", "+00:00"))
        except (KeyError, ValueError):
            continue
        if t < now - timedelta(hours=1) or (e["t"], (e.get("title") or "").lower()) in seen:
            continue
        seen.add((e["t"], (e.get("title") or "").lower()))
        secs = (t - now).total_seconds()
        if secs <= 0:
            cd, state = "已公布", ""
        else:
            d, rem = divmod(int(secs), 86400)
            cd = (f"{d} 日 " if d else "") + f"{rem // 3600} 小時 {rem % 3600 // 60} 分"
            state = " <span class='neg'>🔒 唔開新倉</span>" if secs <= hours * 3600 else ""
        rows += (f"<tr><td>{t:%m-%d %H:%M}</td>"
                 f"<td style='color:#0f62fe;font-weight:600'>{t.astimezone(london):%m-%d %H:%M}</td>"
                 f"<td style='color:#198754;font-weight:600'>{t.astimezone(HK_TZ):%m-%d %H:%M}</td>"
                 f"<td>High</td><td style='font-weight:600'>{esc(e.get('title') or '')}</td><td><b>{cd}</b>{state}</td></tr>")
        if len(seen) >= 12:
            break
    rows = rows or "<tr><td colspan='6' class='muted' style='text-align:center'>近期冇美國高影響數據</td></tr>"
    upd = esc(str(doc.get("updated_utc") or "")[:16].replace("T", " "))
    src = esc("、".join(f"{k} {v}" for k, v in (doc.get("sources") or {}).items()))
    return (f"<div class='section'><h2>📅 美國數據日曆（ForexFactory USD High＋FOMC）</h2>"
            f"<p class='muted' style='font-size:12px'>真倉喺數據公布前 {hours:g} 小時至公布一刻唔開新倉（R348，RISK_LADDER §6d）；"
            f"已有倉照原有規則管理。</p>"
            f"<div class='scroll'><table><tr><th>公布時間 (UTC)</th><th style='color:#0f62fe'>倫敦</th>"
            f"<th style='color:#198754'>香港</th><th>衝擊</th><th>經濟指標</th><th>倒數</th></tr>{rows}</table></div>"
            f"<p class='muted' style='font-size:12px'>日曆更新 {upd} UTC・來源 {src}</p></div>")


def build_strategies_page(data):
    side_zh = {1: ("做多", "pos"), -1: ("做空", "neg"), 0: ("空手", "muted"), None: ("不知道", "muted")}
    head = (f"<div class='nav'><div class='brand'><h1 class='page-title'>🧭 策略總表</h1></div>{page_nav('strategies')}</div>"
            "<p class='muted'>全部策略與現時持倉方向，每 60 秒更新。真錢策略排最前；同一商品有策略做多、有策略做空時會標出來——"
            "放在同一個期貨戶口，好倉淡倉會互相對銷。</p>")
    sm = data["summary"]
    cards = (f"<div class='grid'><div class='card'><div class='card-title'>做多</div><div class='card-value pos'>{sm['long']}</div></div>"
             f"<div class='card'><div class='card-title'>做空</div><div class='card-value neg'>{sm['short']}</div></div>"
             f"<div class='card'><div class='card-title'>空手</div><div class='card-value'>{sm['flat']}</div></div>"
             f"<div class='card'><div class='card-title'>未有數據</div><div class='card-value muted'>{sm['unknown']}</div></div></div>")
    if data["conflicts"]:
        warn = "".join(f"<li><b>{esc(c['market'])}</b>：做多 {esc('、'.join(c['long']))}；做空 {esc('、'.join(c['short']))}</li>" for c in data["conflicts"])
        conflict = (f"<div class='section' style='border-left:5px solid #dc3545'><b>⚠️ 方向相反</b><ul style='margin:6px 0 0 18px'>{warn}</ul>"
                    "<p class='muted' style='font-size:12px;margin-top:6px'>紙上策略不受影響；如果其中有真錢策略、或將來把紙上策略落實盤，"
                    "放在同一戶口會對銷，請分開戶口或分合約。</p></div>")
    else:
        conflict = "<div class='section' style='border-left:5px solid #198754'>✅ 現時沒有同一商品方向相反的策略。</div>"
    trs = ""
    for r in data["rows"]:
        zh, cls = side_zh.get(r["pos"]["side"], side_zh[None])
        lots = r["pos"].get("lots") or 0
        pos_txt = f"<b class='{cls}'>{zh}</b>" + (f" × {lots:g}" if r["pos"]["side"] in (1, -1) and lots else "")
        if r.get("signal_only") and r["pos"]["side"] is not None:
            pos_txt = f"訊號 {pos_txt}"
        since = r["pos"].get("since")
        trs += (f"<tr><td><a href='{esc(r['link'])}'>{esc(r['name'])}</a></td>"
                f"<td>{'<span class=neg>🔴 真錢</span>' if r['real'] else '📒 紙上'}</td><td>{esc(r['market'])}</td>"
                f"<td>{pos_txt}<div class='muted' style='font-size:11px'>{esc(r['pos'].get('detail') or '')}"
                + (f"（{esc(str(since)[5:16])}）" if since else "") + "</div></td>"
                f"<td style='font-size:12px'>{esc(r['style'])}</td><td style='font-size:12px'>{esc(r['hold'])}</td>"
                f"<td style='font-size:12px'>{esc(r['notify'])}</td></tr>")
    table = (f"<div class='section print-flow'><div class='scroll'><table class='print-flow'><tr><th>策略</th><th>類別</th><th>商品</th><th>現時持倉</th>"
             f"<th>方向風格</th><th>持倉時間</th><th>通知</th></tr>{trs}</table></div>"
             f"<p class='muted' style='font-size:12px'>更新 {esc(data['updated_utc'])} UTC・JSON：<a href='?view=strategies&amp;format=json'>?view=strategies&amp;format=json</a></p></div>")
    real = build_futu_real_section(data.get("futu_real"))
    real += build_us_data_section(us_data_calendar_doc())   # [R348] 美國數據日曆
    notes = ("<div class='section'><b>使用提醒</b><ul style='margin:6px 0 0 18px; font-size:13px'>"
             "<li>真錢策略之間不會衝突：錦囊做黃金、蛇蟠陣做恒指；但兩者共用資金與保證金。</li>"
             "<li>蛇蟠陣（順勢）與地載陣（逆市）在大升大跌日方向經常相反；地載陣落實盤時，請用另一個戶口或子戶口。</li>"
             "<li>地載陣幾組條件相近、經常同日同向，只是互相對照；實盤只選一組（建議地載・衡）。</li>"
             "<li>雲垂陣（賣期權）、風揚陣・方向一（週權勒式）嘅富途實倉見上面「💼 富途實倉（按陣）」。</li></ul></div>")
    # [R162] 🖨️ 列印成 PDF（PRINT_CSS）；唔用 meta refresh（列印視窗開住會重載）→ 改 JS，列印中唔重載
    return html_page("策略總表", head + print_toolbar_html("🧭 策略總表") + cards + conflict + real + table + notes,
                     head_extra=PRINT_CSS + "<script>setTimeout(function r(){if(window.__printing){setTimeout(r,60000)}else{location.reload()}},60000)</script>")


def futu_quote_time_hkt(code, qt, has_px):
    """[R151] 富途快照時間 → 香港時間（港股／港期係香港時間；美國合約係美東時間，要轉）。冇報價就講原因。"""
    if not qt:
        return "冇行情權限（用富途估值）" if str(code).startswith("US.") and not has_px else "—"
    try:
        t = datetime.strptime(str(qt)[:19], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return esc(str(qt)[:16])
    if str(code).startswith("US."):
        t = t.replace(tzinfo=ZoneInfo("America/New_York")).astimezone(HK_TZ)
    return t.strftime("%m-%d %H:%M") + " HKT"


def futu_delta_budget_html(d):
    """[R155] 雲垂陣 Δ 預算：月跨式 Δ、對沖 Δ、含對沖淨 Δ（界線 ±band），同仲有幾多空間。"""
    if not d:
        return ""
    g = lambda v: "—" if not isinstance(v, (int, float)) else f"{v:+.2f}"
    cls = "neg" if abs(d["net"]) > d["band"] else ""
    return (f"<div style='font-size:13px; margin:4px 0'>Δ（MHI 手）：月跨式 {g(d.get('straddle'))}｜期貨對沖 {g(d.get('hedge'))}｜"
            f"<b class='{cls}'>含對沖淨 {g(d['net'])}</b>（界線 ±{d['band']:g}）"
            f"｜預算：再加 Δ 最多 {max(d['room_up'], 0):.2f}、再減最多 {max(d['room_down'], 0):.2f}"
            + (f"｜恒指全部淨 {g(d.get('hsi_all'))}（連週權、人手倉）" if d.get("hsi_all") is not None else "") + "</div>")


def build_futu_real_section(fr):
    """[R151] 💼 富途實倉（按陣）：每陣一格，配對唔到嘅入「未配對」。"""
    if not fr:
        return ("<div class='section'><b>💼 富途實倉（按陣）</b><p class='muted'>未有數據"
                "（使用者部機 auto_risk 未推上嚟）。</p></div>")
    f = lambda v, d=2: "—" if v is None else (f"{v:,.{d}f}".rstrip("0").rstrip(".") if d else f"{v:,.0f}")
    age = fr.get("age_min")
    fresh = (f"<span class='neg'>⚠ 數據已經 {age:,} 分鐘冇更新</span>" if fr.get("stale") and age is not None
             else "週末休市，星期一 06:00 起恢復更新" if fr.get("weekend")
             else f"{age} 分鐘前" if age is not None else "")
    acc = "".join(f"<div>{esc(a)}</div>" for a in fr.get("account_alerts") or [])
    out = (f"<div class='section print-flow'><b>💼 富途實倉（按陣）</b>"
           f"<p class='muted' style='font-size:12px'>富途期貨戶口實際持倉，每 15 分鐘更新；更新 {esc(fr.get('run_hkt') or '—')} HKT（{fresh}）。"
           "價格只作監控，冇行情權限嘅美國期權用富途持倉估值。期貨持倉盈虧＝開倉至今（對富途 App「持倉盈虧」）。由總指揮按規則配對去各陣。</p>"
           + (f"<div style='border-left:5px solid #dc3545; padding-left:8px; margin:6px 0'>{acc}</div>" if acc else ""))
    for t in fr.get("teams") or []:
        stops = "、".join(f"{esc(s['name'])} 用咗 {s['use'] * 100:.0f}%" for s in t.get("stops") or [])
        alerts = "".join(f"<div class='neg'>{esc(a)}</div>" for a in t.get("alerts") or [])
        trs = "".join(
            f"<tr><td>{esc(r['code'].replace('HK.', '').replace('US.', ''))}<div class='muted' style='font-size:11px'>{esc(r['name'])}</div></td>"
            f"<td>{esc(r['use'])}</td><td class='{'neg' if r['qty'] < 0 else 'pos'}'>{'沽' if r['qty'] < 0 else '買'} {abs(r['qty']):g}</td>"
            f"<td>{f(r['open_price'])}</td><td>{f(r['bid'])}／{f(r['ask'])}／{f(r['last'])}</td>"
            f"<td class='{'pos' if (r['futu_pl'] or 0) >= 0 else 'neg'}'>{f(r['futu_pl'], 0)} {r['ccy']}</td>"
            f"<td style='font-size:11px'>{futu_quote_time_hkt(r['code'], r['quote_time'], any(r.get(k) for k in ('bid', 'ask', 'last')))}</td></tr>"
            for r in t["rows"])
        out += (f"<div class='print-keep' style='margin-top:10px'><b>{t['icon']} {esc(t['team'])}</b>"
                + (f" <a href='{esc(t['link'])}' style='font-size:12px'>→ 詳細頁</a>" if t.get("link") else "")
                + f"<span class='muted' style='font-size:12px'>　{esc(t['desc'])}；止損：{esc(t['stop'])}"
                + (f"；{stops}" if stops else "") + f"</span>{alerts}" + futu_delta_budget_html(t.get("delta"))
                + (f"<div class='scroll'><table><tr><th>合約</th><th>用途</th><th>持倉</th><th>開倉價</th><th>買／賣／最後</th>"
                   f"<th>持倉盈虧</th><th>報價時間（香港）</th></tr>{trs}</table></div>" if trs else "<div class='muted'>而家冇實倉。</div>")
                + "</div>")
    return out + "</div>"


def handle_strategies_get(req):
    data = strategies_data()
    if req.args.get("format") == "json":
        return _json_response(data)
    return build_strategies_page(data)


def handle_futu_range_get(req, default_symbol=FUTU_RANGE_DEFAULT):
    if req.args.get("report"):                                   # [R99] 四個時點的預測／檢討
        symbol = _futu_text(req.args.get("symbol"), 32).upper() or default_symbol
        try:
            kind = req.args.get("report")
            if kind == "signals":                                    # [R101] 排程取未發的通知
                result = futu_signals_report(symbol, req.args.get("ack"))
            elif kind == "peak":
                result = {"status": "ok", **(futu_peak_status(symbol) or {})}
            elif kind == "paper":                                    # [R116] 紙上交易狀態、統計、逐筆紀錄
                result = futu_paper_report(symbol)
            elif kind == "accuracy":                                 # [R104] 日／週／月過去每一次預測的誤差
                acc = futu_range_data(symbol)["accuracy"]
                result = {"status": "ok", "symbol": symbol,
                          **{k: {**v, "recent": None} for k, v in acc.items()}}
            else:
                result = futu_report(symbol, kind)
        except StorageError as exc:
            print(f"⚠️ [Futu 報告失敗] {exc}", flush=True)
            result = {"status": "error", "reason": "storage"}
        if req.args.get("format") == "text":
            body = result.get("text") or f"[{result.get('status')}] {result.get('reason', '')}"
            return body, (200 if result["status"] in ("ok", "skip", "empty") else 503), {"Content-Type": "text/plain; charset=utf-8"}
        return _json_response(result, 200 if result["status"] in ("ok", "skip", "empty") else 503)
    try:
        data = futu_range_data(req.args.get("symbol") or default_symbol)
    except StorageError as exc:
        print(f"⚠️ [Futu 波幅讀取失敗] {exc}", flush=True)
        if req.args.get("format") == "json":
            return _json_response({"status": "error", "message": "storage read failed"}, 503)
        return html_page("風揚陣・即月期貨波幅", "<div class='banner' style='background:#fff3cd; color:#856404;'>"
                                         "⚠️ 讀取失敗，請查看 Cloud Logging。</div>"), 503
    if req.args.get("format") == "json":
        return _json_response({"status": "ok" if data["rows"] else "empty", **data}, 200)
    return build_futu_range_page(data)


def _pc_periods(rows, kind):
    """[R354] 日線 rows → 週／月 OHLC（週用 ISO 週，key 同 accuracy 記錄一致；label＝該段第一日）。"""
    out = {}
    for r in rows:
        k = _peak_key(r["date"], kind)
        g = out.get(k)
        if g is None:
            out[k] = {"key": k, "date": r["date"], "high": r["high"], "low": r["low"], "close": r["close"], "n": 1}
        else:
            g.update(high=max(g["high"], r["high"]), low=min(g["low"], r["low"]), close=r["close"], n=g["n"] + 1)
    items = list(out.values())
    if items and items[0]["n"] < (4 if kind == "week" else 15):      # 數據由段中開始嘅第一段唔完整，剔走（最後一段係進行中，保留）
        items = items[1:]
    return items


def _pc_block(cid, title, items, pred, presets, default_n, note=""):
    """[R354] 一個可放大縮小嘅高低收圖：items=[{key,date,high,low,close}]，pred={key:(低,高)}。前端 _pcInit 畫。"""
    if len(items) < 2:
        return ""
    data = [[it["date"] if len(it["key"]) != 7 else it["key"], it["high"], it["low"], it["close"]]
            + list(pred.get(it["key"], (None, None))) + ([1] if it.get("today") else []) for it in items]
    btns = "".join(f"<button type='button' class='pc-btn' data-n='{n}'>{lab}</button>" for n, lab in presets)
    real = [i for i, it in enumerate(items) if it.get("close") is not None]
    last = items[real[-1]]
    return (f"<h3 style='margin:14px 0 4px;'>{title}</h3>"
            f"<div style='display:flex; flex-wrap:wrap; gap:6px; align-items:center; margin-bottom:6px;' id='{cid}-tools'>{btns}"
            "<button type='button' class='pc-btn' data-z='0.7'>＋ 放大</button><button type='button' class='pc-btn' data-z='1.4'>－ 縮小</button>"
            f"<span class='muted' style='font-size:12px;'>最新 {esc(data[real[-1]][0])}：高 {last['high']:,.0f}／低 {last['low']:,.0f}／收 {last['close']:,.0f}{esc(note)}</span></div>"
            f"<div id='{cid}-info' style='font-size:12px; color:#6c757d; min-height:18px; margin-bottom:4px;'></div>"
            # [R354b] 使用者 10-29「加上捲軸，圖片範圍高度和闊度都加大 50%」：圖闊 150%（外框橫向捲軸），高度跟住 ×1.5
            # [R354c] 使用者 10-29「移除時間捲軸」
            f"<div style='overflow-x:auto; border-radius:8px;'>"
            f"<svg id='{cid}' viewBox='0 0 1000 300' style='width:150%; max-width:none; height:auto; display:block; background:#15181d; border-radius:8px; touch-action:none; cursor:grab;' "
            f"role='img' aria-label='{esc(title)}'></svg></div>"
            f"<script>_pcInit('{cid}',{json.dumps(data, ensure_ascii=False)},{int(default_n)});</script>")


def futu_price_chart(rows, data=None):
    """[R354] 高低收連續曲線：日線＋週＋月（投資人意見→使用者 10-29：高藍、低紅、收白、連續；加系統預測黃色帶；
    可以放大縮小；加 data point、mouse over 顯示數值；「做埋週同月，放喺底；ES、NQ 一齊做」）。深色底（白線喺白底睇唔到）。"""
    rows = [r for r in rows if r.get("high") and r.get("low") and r.get("close")]
    if len(rows) < 2:
        return ""
    acc = (data or {}).get("accuracy") or {}
    periods = ((data or {}).get("peak") or {}).get("periods") or {}

    def preds(kind):
        out = {r["key"]: (r["low"], r["high"]) for r in (acc.get(kind) or {}).get("records") or [] if r.get("high") and r.get("low")}
        fc = (periods.get(kind) or {}).get("forecast") or {}
        key = (periods.get(kind) or {}).get("key")
        if kind != "day" and key and fc.get("high") and fc.get("low"):
            out.setdefault(key, (fc["low"], fc["high"]))       # 未完嘅本週／本月：用而家嘅預測
        today = (data or {}).get("forecast") or {}
        if kind == "day" and today.get("high") and today.get("low") and len(str(today.get("date", ""))) == 10:
            out.setdefault(today["date"], (today["low"], today["high"]))   # [R354c] 使用者 10-29「加上今天的預測範圍」
        return out

    day_items = [{"key": r["date"], **r} for r in rows]
    fd = str(((data or {}).get("forecast") or {}).get("date", ""))
    if len(fd) == 10 and fd > rows[-1]["date"]:                  # [R354c] 今日未有日線（例如 ES 開市前）：加一點只有預測帶
        day_items.append({"key": fd, "date": fd, "high": None, "low": None, "close": None})
    if len(fd) == 10 and day_items[-1]["key"] == fd:
        day_items[-1] = {**day_items[-1], "today": True}             # 前端用粗黃直線標今日預測
    legend = ("<div style='display:flex; flex-wrap:wrap; gap:16px; font-size:12px; color:#6c757d; margin-bottom:6px;'>"
              "<span><span style='display:inline-block; width:14px; height:3px; background:#4f9dff; vertical-align:middle;'></span> 高</span>"
              "<span><span style='display:inline-block; width:14px; height:3px; background:#ff5c5c; vertical-align:middle;'></span> 低</span>"
              "<span><span style='display:inline-block; width:14px; height:3px; background:#ffffff; outline:1px solid #999; vertical-align:middle;'></span> 收</span>"
              "<span><span style='display:inline-block; width:14px; height:10px; background:#f2c94c; opacity:0.6; vertical-align:middle;'></span> 系統預測高低（開始前，黃色帶；最右係今日預測）</span>"
              "<span>滑鼠滾輪放大縮小、拖動左右移；手機兩隻手指拉闊／收窄、一隻手指拖動；指住睇數值</span></div>")
    return (legend + "<style>.pc-btn{border:1px solid #ced4da;background:#fff;border-radius:6px;padding:3px 10px;font-size:12px;cursor:pointer}"
            ".pc-btn.on{background:#0f62fe;color:#fff;border-color:#0f62fe}</style><script>" + _PC_JS + "</script>"
            + _pc_block("pc-day", "📅 日線", day_items, preds("day"), ((22, "1 個月"), (66, "3 個月"), (132, "6 個月"), (0, "全部")), 66)
            + _pc_block("pc-week", "🗓️ 週線（每點＝一星期，日期係該星期第一個交易日）", _pc_periods(rows, "week"), preds("week"),
                        ((13, "3 個月"), (26, "6 個月"), (0, "全部")), 0)
            + _pc_block("pc-month", "🈷️ 月線（每點＝一個月）", _pc_periods(rows, "month"), preds("month"), ((6, "6 個月"), (0, "全部")), 0))


# [R354] 高低收圖前端：放大縮小、拖動、手機雙指、data point、指住彈數值框；y 軸跟可見範圍
_PC_JS = r"""window._pcInit=window._pcInit||function(id,D,n0){
const svg=document.getElementById(id),info=document.getElementById(id+'-info'),tools=document.getElementById(id+'-tools');
if(!svg||!D.length)return;
const W=1000,H=300,L=60,R=56,T=12,B=26;let a=0,b=D.length-1,hov=-1,st=1;
const f=v=>Math.round(v).toLocaleString('en-US');
function clamp(){const n=D.length;let w=Math.max(Math.min(5,n-1),b-a);if(w>n-1)w=n-1;if(a<0)a=0;b=a+w;if(b>n-1){b=n-1;a=b-w;}a=Math.round(a);b=Math.round(b);}
function draw(){clamp();const S=D.slice(a,b+1);let lo=1e18,hi=-1e18;
 S.forEach(r=>{lo=Math.min(lo,r[2]??1e18,r[4]??1e18);hi=Math.max(hi,r[1]??-1e18,r[5]??-1e18);});
 const sp=(hi-lo)||1;lo-=sp*.05;hi+=sp*.05;st=(W-L-R)/Math.max(1,S.length-1);
 const X=i=>L+i*st,Y=v=>T+(H-T-B)*(1-(v-lo)/(hi-lo));let o='';
 for(let k=0;k<5;k++){const v=lo+(hi-lo)/4*k;o+=`<line x1="${L}" x2="${W-R}" y1="${Y(v).toFixed(1)}" y2="${Y(v).toFixed(1)}" stroke="#2b2f36"/><text x="${L-6}" y="${(Y(v)+4).toFixed(1)}" text-anchor="end" font-size="11" fill="#9aa0a6">${f(v)}</text><text x="${W-4}" y="${(Y(v)+4).toFixed(1)}" text-anchor="end" font-size="11" fill="#9aa0a6">${f(v)}</text>`;}
 let seg=[];const flush=()=>{if(seg.length>1){const t=seg.map(i=>X(i).toFixed(1)+','+Y(S[i][5]).toFixed(1)).join(' '),bo=seg.slice().reverse().map(i=>X(i).toFixed(1)+','+Y(S[i][4]).toFixed(1)).join(' ');
  o+=`<polygon points="${t} ${bo}" fill="#f2c94c" fill-opacity="0.30"/><polyline points="${t}" fill="none" stroke="#f2c94c" stroke-dasharray="3 3" stroke-opacity="0.8"/><polyline points="${bo}" fill="none" stroke="#f2c94c" stroke-dasharray="3 3" stroke-opacity="0.8"/>`;}
  else if(seg.length===1){const i=seg[0];o+=`<rect x="${(X(i)-4).toFixed(1)}" y="${Y(S[i][5]).toFixed(1)}" width="8" height="${Math.max(1,Y(S[i][4])-Y(S[i][5])).toFixed(1)}" fill="#f2c94c" fill-opacity="0.45" stroke="#f2c94c" stroke-dasharray="3 3"/>`;}seg=[];};
 S.forEach((r,i)=>{if(r[4]!=null&&r[5]!=null)seg.push(i);else flush();});flush();
 S.forEach((r,i)=>{if(!r[6]||r[4]==null)return;const x=X(i),yh=Y(r[5]),yl=Y(r[4]);   // [R354c] 今日預測：粗黃直線（[R354d] 剷走旁邊文字；[R354e] 使用者 10-29 移除黃色橫線）
  o+=`<line x1="${x.toFixed(1)}" x2="${x.toFixed(1)}" y1="${yh.toFixed(1)}" y2="${yl.toFixed(1)}" stroke="#f2c94c" stroke-width="3"/>`;});
 const ln=(k,c,wd)=>`<polyline points="${S.map((r,i)=>r[k]==null?'':X(i).toFixed(1)+','+Y(r[k]).toFixed(1)).filter(Boolean).join(' ')}" fill="none" stroke="${c}" stroke-width="${wd}" stroke-linejoin="round"/>`;
 o+=ln(1,'#4f9dff',1.6)+ln(2,'#ff5c5c',1.6)+ln(3,'#ffffff',2);
 const pr=S.length<=70?2.6:S.length<=140?1.8:1.2;
 S.forEach((r,i)=>{if(r[3]==null)return;const x=X(i).toFixed(1);o+=`<circle cx="${x}" cy="${Y(r[1]).toFixed(1)}" r="${pr}" fill="#4f9dff"/><circle cx="${x}" cy="${Y(r[2]).toFixed(1)}" r="${pr}" fill="#ff5c5c"/><circle cx="${x}" cy="${Y(r[3]).toFixed(1)}" r="${pr}" fill="#ffffff"/>`;});
 const every=Math.max(1,Math.ceil(S.length/10));
 S.forEach((r,i)=>{if(i%every===0&&X(i)<W-40){const lab=r[0].length===7?r[0]:(S.length>70?r[0].slice(2,7):r[0].slice(5));o+=`<text x="${X(i).toFixed(1)}" y="${H-8}" font-size="11" fill="#9aa0a6">${lab}</text>`;}});
 if(hov>=a&&hov<=b){const i=hov-a,r=S[i],x=X(i);o+=`<line x1="${x.toFixed(1)}" x2="${x.toFixed(1)}" y1="${T}" y2="${H-B}" stroke="#9aa0a6" stroke-dasharray="2 3"/>`;
  [[1,'#4f9dff'],[2,'#ff5c5c'],[3,'#ffffff']].forEach(([k,c])=>{if(r[k]!=null)o+=`<circle cx="${x.toFixed(1)}" cy="${Y(r[k]).toFixed(1)}" r="4.5" fill="${c}" stroke="#15181d" stroke-width="1.5"/>`;});
  const rowsT=[[r[0]+(r[3]==null?'（今日，未有數據）':''),'#e8eaed']].concat(r[3]!=null?[['高 '+f(r[1]),'#4f9dff'],['低 '+f(r[2]),'#ff5c5c'],['收 '+f(r[3]),'#ffffff']]:[]).concat(r[4]!=null?[['預測 '+f(r[4])+'～'+f(r[5]),'#f2c94c']]:[]);
  const bw=160,bh=12+rowsT.length*16,bx=x+12+bw>W-R?x-12-bw:x+12,by=Math.min(Math.max(T,Y(r[1]??r[5]??lo)-bh/2),H-B-bh);
  o+=`<rect x="${bx.toFixed(1)}" y="${by.toFixed(1)}" width="${bw}" height="${bh}" rx="6" fill="#0b0d10" fill-opacity="0.92" stroke="#3c4043"/>`;
  rowsT.forEach((t,k)=>{o+=`<text x="${(bx+10).toFixed(1)}" y="${(by+20+k*16).toFixed(1)}" font-size="12" fill="${t[1]}">${t[0]}</text>`;});
  info.textContent=`${r[0]}`+(r[3]!=null?`　高 ${f(r[1])}　低 ${f(r[2])}　收 ${f(r[3])}`:'　今日未有數據')+(r[4]!=null?`　預測 ${f(r[4])}～${f(r[5])}`:'');}
 else info.textContent=`顯示 ${S[0][0]} 至 ${S[S.length-1][0]}（${S.length} 點）`;
 svg.innerHTML=o;}
function idxAt(cx){const r=svg.getBoundingClientRect();return a+Math.round(((cx-r.left)/r.width*W-L)/st);}
function zoom(fac,c){c=c==null?(a+b)/2:c;const w=Math.max(5,(b-a)*fac);a=c-(c-a)*fac;b=a+w;draw();}
tools.querySelectorAll('.pc-btn').forEach(el=>el.addEventListener('click',()=>{
 if(el.dataset.z){zoom(+el.dataset.z);}else{const n=+el.dataset.n;b=D.length-1;a=n?b-n:0;draw();
 tools.querySelectorAll('.pc-btn[data-n]').forEach(x=>x.classList.toggle('on',x===el));}}));
svg.addEventListener('wheel',e=>{e.preventDefault();zoom(e.deltaY<0?0.8:1.25,idxAt(e.clientX));},{passive:false});
let drag=null;
svg.addEventListener('mousedown',e=>{drag={x:e.clientX,a,b};svg.style.cursor='grabbing';});
window.addEventListener('mouseup',()=>{drag=null;svg.style.cursor='grab';});
svg.addEventListener('mousemove',e=>{if(drag){const r=svg.getBoundingClientRect();const d=(e.clientX-drag.x)/r.width*W/st;a=drag.a-d;b=drag.b-d;}hov=idxAt(e.clientX);draw();});
svg.addEventListener('mouseleave',()=>{hov=-1;draw();});
let t0=null;
svg.addEventListener('touchstart',e=>{const t=e.touches;t0=t.length===2?{d:Math.abs(t[0].clientX-t[1].clientX),a,b,c:idxAt((t[0].clientX+t[1].clientX)/2)}:{x:t[0].clientX,a,b};hov=idxAt(t[0].clientX);draw();},{passive:true});
svg.addEventListener('touchmove',e=>{const t=e.touches;if(!t0)return;e.preventDefault();
 if(t.length===2&&t0.d){const d=Math.abs(t[0].clientX-t[1].clientX)||1,fac=t0.d/d,c=t0.c;a=c-(c-t0.a)*fac;b=c+(t0.b-c)*fac;}
 else if(t.length===1&&t0.x!=null){const r=svg.getBoundingClientRect();const dd=(t[0].clientX-t0.x)/r.width*W/st;a=t0.a-dd;b=t0.b-dd;hov=idxAt(t[0].clientX);}
 draw();},{passive:false});
svg.addEventListener('touchend',()=>{t0=null;});
b=D.length-1;a=n0?Math.max(0,b-n0):0;draw();
const box=svg.parentElement;if(box&&box.scrollWidth>box.clientWidth){const go=()=>{box.scrollLeft=box.scrollWidth;};go();requestAnimationFrame(go);window.addEventListener('load',go);}   // [R354b] 預設拉到最右邊（最近）
tools.querySelectorAll('.pc-btn[data-n="'+n0+'"]').forEach(x=>x.classList.add('on'));
};"""


def futu_range_chart(rows):
    """每日波幅柱狀圖＋20 日平均線（單一 y 軸），每根柱有原生提示框。"""
    if len(rows) < 2:
        return ""
    w, h, pad_l, pad_b, pad_t = 1000, 260, 52, 26, 12
    top = max(row["range"] for row in rows) * 1.08 or 1
    step = (w - pad_l - 8) / len(rows)
    bar_w = max(1.0, step - 2)                   # 柱間留 2px 空隙
    y = lambda v: pad_t + (h - pad_t - pad_b) * (1 - v / top)
    ticks = [top / 4 * i for i in range(5)]
    grid = "".join(f"<line x1='{pad_l}' x2='{w - 8}' y1='{y(t):.1f}' y2='{y(t):.1f}' stroke='#e9ecef'/>"
                   f"<text x='{pad_l - 6}' y='{y(t) + 4:.1f}' text-anchor='end' font-size='11' fill='#6c757d'>{t:,.0f}</text>"
                   for t in ticks)
    bars, avg_pts = [], []
    for i, row in enumerate(rows):
        x = pad_l + i * step + 1
        top_y = y(row["range"])
        pct = "—" if row["range_pct"] is None else f"{row['range_pct']:.2f}%"
        bars.append(f"<rect x='{x:.1f}' y='{top_y:.1f}' width='{bar_w:.1f}' height='{max(0.5, h - pad_b - top_y):.1f}' "
                    f"rx='{min(2.0, bar_w / 2):.1f}' fill='#4f83cc'><title>{esc(row['date'])}  波幅 {row['range']:,.0f}（{pct}）"
                    f"\n開 {row['open']:,.0f}  高 {row['high']:,.0f}  低 {row['low']:,.0f}  收 {row['close']:,.0f}"
                    + (f"\nHAR 預測 {row['forecast']:,.0f}（80%：{row['forecast_lo']:,.0f}–{row['forecast_hi']:,.0f}）"
                       if row.get("forecast") else "") + "</title></rect>")
        window = [r["range"] for r in rows[max(0, i - 19):i + 1]]
        if len(window) == 20:
            avg_pts.append(f"{x + bar_w / 2:.1f},{y(sum(window) / 20):.1f}")
    line = (f"<polyline points='{' '.join(avg_pts)}' fill='none' stroke='#161616' stroke-width='2'/>"
            if len(avg_pts) > 1 else "")
    har_pts = [f"{pad_l + i * step + 1 + bar_w / 2:.1f},{y(min(row['forecast'], top)):.1f}"
               for i, row in enumerate(rows) if row.get("forecast")]
    if len(har_pts) > 1:                          # [R98] HAR 預測線（虛線，跟平均線用線型區分）
        line += (f"<polyline points='{' '.join(har_pts)}' fill='none' stroke='#d97706' stroke-width='2' "
                 f"stroke-dasharray='5 3'/>")
    months, labels = set(), []
    for i, row in enumerate(rows):
        if row["date"][:7] not in months:
            months.add(row["date"][:7])
            if i and pad_l + i * step < w - 40:          # 太靠右邊的月份標籤會被切掉，略過
                labels.append(f"<text x='{pad_l + i * step:.1f}' y='{h - 8}' font-size='11' fill='#6c757d'>{row['date'][2:7]}</text>")
    legend = ("<div style='display:flex; gap:16px; font-size:12px; color:#6c757d; margin-bottom:6px;'>"
              "<span><span style='display:inline-block; width:10px; height:10px; background:#4f83cc; border-radius:2px;'></span> 每日波幅（高−低）</span>"
              "<span><span style='display:inline-block; width:14px; height:2px; background:#161616; vertical-align:middle;'></span> 20 日平均</span>"
              "<span><span style='display:inline-block; width:14px; border-top:2px dashed #d97706; vertical-align:middle;'></span> HAR 預測（當天開始前）</span></div>")
    return (f"{legend}<svg viewBox='0 0 {w} {h}' style='width:100%; height:auto;' role='img' "
            f"aria-label='過去一年每日波幅柱狀圖'>{grid}{''.join(bars)}{line}{''.join(labels)}</svg>")


FY_CSS = """<style>
.fy-hero { display:flex; flex-wrap:wrap; gap:8px 18px; align-items:center; background:var(--card); border-radius:14px;
           padding:14px 18px; margin-bottom:18px; box-shadow:0 4px 15px rgba(0,0,0,.04); font-size:14px; }
.fy-hero b { font-size:20px; }
.fy-legend { font-size:12px; color:var(--muted); margin:-8px 0 18px; }
.fy-warn { background:#fff4e5; color:#7a4a00; border:1px solid #f0b45a; border-radius:10px; padding:10px 14px; margin:0 0 18px; font-size:13.5px; line-height:1.6; }  /* [R229] */
.fy-grid { display:grid; gap:16px; grid-template-columns:repeat(auto-fit,minmax(300px,1fr)); margin-bottom:24px; }
.fy-card { background:var(--card); border-radius:16px; padding:18px 18px 14px; box-shadow:0 4px 15px rgba(0,0,0,.04);
           border-top:4px solid var(--primary); }
.fy-card.week { border-top-color:#0aa06e; } .fy-card.month { border-top-color:#6d5bd0; }
.fy-card h2 { font-size:17px; margin:0 0 2px; } .fy-date { font-size:14px; font-weight:600; color:var(--muted); margin-left:4px; } .fy-sub { font-size:12px; color:var(--muted); margin-bottom:12px; }
.fy-big { font-size:28px; font-weight:800; line-height:1.1; } .fy-band { font-size:13px; color:var(--muted); }
.fy-row { display:flex; justify-content:space-between; gap:8px; font-size:14px; padding:6px 0; border-bottom:1px dashed #e9ecef; }
.fy-bar { height:8px; background:#eef1f4; border-radius:4px; overflow:hidden; margin:4px 0 2px; }
.fy-bar > div { height:100%; background:var(--primary); border-radius:4px; }
.fy-side { margin-top:12px; } .fy-side h3 { font-size:14px; margin:0 0 6px; }
.fy-sig { font-size:13px; line-height:1.55; padding:3px 0 3px 2px; }
.fy-note { font-size:11.5px; color:var(--muted); margin-top:10px; line-height:1.5; }
.fy-howto-makeup { margin-top:10px; padding:10px 12px; border-radius:10px; background:rgba(37,99,235,.08); font-size:13.5px; line-height:1.6; }  /* [R180] */
.fy-howto-iv { margin:10px 0; font-size:13.5px; }  /* [R178] */
.fy-howto-prob { margin-top:10px; padding:10px 12px; border-radius:10px; background:rgba(217,119,6,.08); font-size:13.5px; line-height:1.6; }  /* [R177] */
.fy-touch { margin-top:10px; font-size:13px; } .fy-touch summary { cursor:pointer; font-weight:700; }
.fy-ttable { width:100%; border-collapse:collapse; margin-top:6px; font-variant-numeric:tabular-nums; }
.fy-ttable th, .fy-ttable td { padding:3px 6px; border-bottom:1px solid #e9ecef; text-align:right; }
.fy-ttable th:first-child, .fy-ttable td:first-child { text-align:left; } .fy-ttable tr.fy-ref td { font-weight:700; background:rgba(127,127,127,.08); }
.fy-pbar { display:inline-block; width:44px; height:6px; margin-right:6px; vertical-align:middle; border-radius:3px;
  background:linear-gradient(90deg, #d97706 var(--p), rgba(127,127,127,.18) var(--p)); }  /* [R176] */
.fy-howto { background:var(--card); border-radius:16px; padding:18px 20px 14px; margin-bottom:18px; box-shadow:0 4px 15px rgba(0,0,0,.04); border-left:5px solid #2f6fed; }
.fy-howto h2 { font-size:17px; margin:0 0 2px; } .fy-howto-status { font-size:14px; font-weight:600; margin:8px 0 10px; padding:8px 12px; border-radius:10px; background:#eef4ff; }
.fy-howto-status.today { background:#e7f7ec; } .fy-steps { margin:0; padding-left:20px; } .fy-steps li { font-size:13.5px; line-height:1.6; margin:6px 0; }
.fy-steps b { color:#2f6fed; } .fy-steps .num { font-weight:700; }
.fy-hist { margin-top:14px; padding-top:10px; border-top:2px solid #eef1f4; } .fy-hist h3 { font-size:14px; margin:0 0 6px; }
.fy-hist table { width:100%; border-collapse:collapse; font-size:12.5px; } .fy-hist th { font-weight:600; color:var(--muted); text-align:right; padding:3px 4px; }
.fy-hist td { text-align:right; padding:4px; border-bottom:1px solid #f1f3f5; white-space:nowrap; } .fy-hist td:first-child, .fy-hist th:first-child { text-align:left; }
.fy-rate { font-size:13px; line-height:1.6; margin-bottom:6px; }
.fy-rng { font-size:11px; color:var(--muted); font-weight:400; }
.fy-hist.day table { font-size:11.5px; } .fy-hist.day td, .fy-hist.day th { padding:4px 2px; }
.fy-hist.day .fy-rng { font-size:10px; }
details.fy-more { background:var(--card); border-radius:16px; padding:14px 18px; margin-bottom:16px; box-shadow:0 4px 15px rgba(0,0,0,.04); }
details.fy-more summary { cursor:pointer; font-weight:700; }
</style>"""
PERIOD_TITLE = {"day": ("📅", "今日", ""), "week": ("🗓️", "本週", "week"), "month": ("🈷️", "本月", "month")}
PEAK_CUT_TEXT = {"day": "16:30", "week": "第 4 個交易日收市", "month": "第 15 個交易日收市"}


def _n(v):
    return "—" if v is None else f"{v:,.0f}"


def _fy_signal_lines(kind, per, side, fired, symbol=None):
    """一邊（高位或低位）的 A／B／C 白話狀態。"""
    s, R = per[side], per["R"]
    high = side == "high"
    zh, new = ("高位", "新高") if high else ("低位", "新低")

    def fired_text(strat):
        e = fired.get(f"{kind}:{per['key']}:{side}:{strat}")
        if not e:
            return None
        when = str(e.get("asof") or e.get("made_utc") or "")[5:16]
        beyond = s["ext"] > e["ext"] if high else s["ext"] < e["ext"]
        if beyond:
            return f"❌ {when} 曾通知，之後又創{new}（判斷錯）"
        return f"✅ {when} 已通知（當時{zh} {_n(e['ext'])}），至今未再創{new}"

    def acc(strat):
        a = _peak_acc(symbol, f"{kind}/{side}/{strat}")
        return f"（回測準確 {a:.0%}）" if a is not None else ""

    if per["over"]:                                               # 已結束：只說有沒有通知過
        return [f"{icon} {name}{acc(k)}：{fired_text(k) or '— 這段沒有觸發'}"
                for k, icon, name in (("A", "🅰️", "耗盡回落"), ("B", "🅱️", "機率法"), ("C", "🅲", "時間點"))]
    a_txt = fired_text("A") or (
        "✅ 條件已達成" if s["A"] else
        f"⏳ 未觸發：已走 {per['range'] / R * 100:.0f}% 預期波幅（要 ≥ 80%），"
        f"離{zh} {_n(s['dist'])} 點（要 ≥ {_n(PEAK_A[1] * R)} 點）")
    b_txt = fired_text("B") or (
        f"✅ 之後再創{new}的機率只有 {s['prob'] * 100:.0f}%" if s["B"] else
        f"⏳ 之後再創{new}的機率 {s['prob'] * 100:.0f}%（低於 5% 才通知）")
    cut_text = futu_market(symbol)["c_cut_day"] if kind == "day" else PEAK_CUT_TEXT[kind]      # [R130]
    if s["C"] is None:
        c_txt = f"⏳ {cut_text}才判斷（屆時要離{zh} ≥ {_n(PEAK_C_BETA * R)} 點）"
    else:
        c_txt = fired_text("C") or ("✅ 條件已達成" if s["C"] else f"✖️ {cut_text}時離{zh}不夠遠，這段不觸發")
    return [f"🅰️ 耗盡回落{acc('A')}：{a_txt}", f"🅱️ 機率法{acc('B')}：{b_txt}", f"🅲 時間點{acc('C')}：{c_txt}"]


def _fy_md(day):
    d = datetime.strptime(day, "%Y-%m-%d")
    return f"{d.month}月{d.day}日（{WEEKDAY_ZH[d.weekday()]}）"


def _fy_period_dates(kind, day):
    """[R105] 卡片標題旁的日期：今日 = 那個交易日；本週 = 週一至週五；本月 = 年月。"""
    if not day or not ARCHIVE_DATE_RE.match(day):
        return ""
    if kind == "day":
        return _fy_md(day)
    d = datetime.strptime(day, "%Y-%m-%d")
    if kind == "week":
        mon = d - timedelta(days=d.weekday())
        return f"{_fy_md(mon.strftime('%Y-%m-%d'))} 至 {_fy_md((mon + timedelta(days=4)).strftime('%Y-%m-%d'))}"
    return f"{d.year}年{d.month}月"


def _fy_hist_label(kind, rec):
    if kind == "day":
        d = datetime.strptime(rec["key"], "%Y-%m-%d")
        return f"{rec['key'][5:]}{WEEKDAY_ZH[d.weekday()]}"
    if kind == "week":
        return f"{rec['first'][5:]} 起"
    return rec["key"]


def _fy_history(kind, acc):
    """[R104] 過去 7 次預測對實際，加全部歷史落在預計範圍的比率。
    [R109] 日：預測高位、低位各有預計範圍，兩邊都落在範圍內才算 ✅；週、月只預測波幅，看波幅。"""
    if not acc or not acc.get("n"):
        return ""
    unit = {"day": "天", "week": "週", "month": "個月"}[kind]
    label = {"day": "交易日", "week": "週", "month": "月"}[kind]
    okp = HL_OK_PCT_BY[kind]                                          # [R126] ✓ 的門檻按日／週／月
    body = ""
    if acc.get("hit_high_n") and all(r.get("high") is not None for r in acc["recent"]):   # [R120] 日、週、月同一格式
        rng_zh = {"day": "全日波幅", "week": "全週波幅", "month": "全月波幅"}[kind]
        rate = (f"🎯 <b>高、低都落在預計範圍：{acc['hit_rate']}%</b>（{acc['n']} {unit}中 {acc['hits']} 次）"
                + (f"・<b>都在 {okp:g}% 內：{acc['within_rate']}%</b>" if acc.get("within_rate") is not None else "") + "<br>"
                f"🕖 近 {len(acc['recent'])} 次有 {acc['recent_hits']} 次落在範圍、{acc.get('recent_within', 0)} 次在 {okp:g}% 內・"
                f"預測高位平均差 {_n(acc.get('mae_high'))} 點、低位 {_n(acc.get('mae_low'))} 點<br>"
                f"📏 各自計：高位 {acc.get('hit_high_rate')}%・低位 {acc.get('hit_low_rate')}%・"
                f"{rng_zh} {acc.get('hit_range_rate')}%（{acc.get('hit_range_n')} {unit}）")

        def side(pred, lo, hi, actual):                               # [R125] 相差 1% 內 → 綠字 ✓；超過 → 紅字 ↑／↓
            diff = actual - pred                                          # [R122] 實際 − 預測：高 → 綠、低 → 紅
            pct = diff / pred * 100 if pred else 0.0
            mark = " ✓" if abs(pct) <= okp else (" ↑" if diff > 0 else " ↓")
            return (f"<td>{_n(pred)}<br><span class='fy-rng'>{_n(lo)}–{_n(hi)}</span></td>"
                    f"<td><b class='{'pos' if mark == ' ✓' else 'neg'}'>{_n(actual)}{mark}</b>"
                    f"<br><span class='fy-rng {pnl_class(diff)}'>{diff:+,.0f}<br>{pct:+.2f}%</span></td>")

        head = (f"<tr><th>{label}</th><th>預測高<br><span class='fy-rng'>預計範圍</span></th><th>實際高</th>"
                "<th>預測低<br><span class='fy-rng'>預計範圍</span></th><th>實際低</th></tr>")
        for r in reversed(acc["recent"]):
            body += (f"<tr><td>{'📝 ' if r.get('live') else ''}{esc(_fy_hist_label(kind, r))}</td>"
                     + side(r["high"], r["high_lo"], r["high_hi"], r["actual_high"])
                     + side(r["low"], r["low_lo"], r["low_hi"], r["actual_low"]) + "</tr>")
        band_zh = f"{HL_BAND_ZH}（每邊約 96%）" if kind == "day" else "按過去各段的極端比例定（1%／99% 分位，每邊約 95%）"
        legend = (f"<div class='fy-note'>📐 <b>預計範圍</b>：按過去預測的準繩，{band_zh}。"
                  f"綠字 ✓ = 實際與預測相差 {okp:g}% 以內（今日 1%、本週 2%、本月 4%，按時間長度放寬）；"
                  f"紅字 = 相差超過 {okp:g}%（↑ 實際較高、↓ 實際較低）。"
                  "實際下面的小字 = 實際 − 預測（點數與百分比；綠 = 實際比預測高、紅 = 比預測低）。"
                  "「落在預計範圍」另計：兩邊同時落在範圍約九成屬正常"
                  + ("；範圍比 10-05 前寬約七成（R119）。" if kind == "day" else "；週、月的段數少，比率會較波動。") + "</div>")
        note = ("📝 = 開市前實時紀錄；其餘為逐日前推重算（只用當時已知的數據）。" if kind == "day" else
                "逐段前推重算：每段只用之前的數據預測，比例也只用之前已完結的段估計。")
    else:
        # [R108] 白話：「80% 區間」→「預計範圍（十次有八次落在這裡）」，「命中」→「落在範圍內」
        rate = (f"🎯 <b>落在預計範圍：{acc['hit_rate']}%</b>（{acc['n']} {unit}中 {acc['hits']} 次；目標約八成）<br>"
                f"🕖 近 {len(acc['recent'])} 次有 {acc['recent_hits']} 次落在範圍內・預測與實際平均差 {_n(acc['mae'])} 點"
                f"（整體{'預測偏低' if acc['bias'] > 0 else '預測偏高'} {_n(abs(acc['bias']))} 點）")
        head = (f"<tr><th>{label}</th><th>預測<br><span class='fy-rng'>預計範圍</span></th>"
                "<th>實際</th><th>差距</th></tr>")
        for r in reversed(acc["recent"]):
            mark = " ↑" if r["actual"] > r["hi"] else (" ↓" if r["actual"] < r["lo"] else " ✓")     # [R121]
            body += (f"<tr><td>{esc(_fy_hist_label(kind, r))}</td>"
                     f"<td>{_n(r['forecast'])}<br><span class='fy-rng'>{_n(r['lo'])}–{_n(r['hi'])}</span></td>"
                     f"<td><b class='{'pos' if mark == ' ✓' else 'neg'}'>{_n(r['actual'])}{mark}</b></td>"
                     f"<td class='{'pos' if r['err'] >= 0 else 'neg'}'>{r['err']:+,.0f}</td></tr>")
        legend = ("<div class='fy-note'>📐 <b>預計範圍</b>：按過去預測的準繩，十次有八次實際波幅會落在這裡。"
                  "綠字 ✓ = 實際落在範圍內；紅字 = 跑出範圍（↑ 比上限大、↓ 比下限細）。差距 = 實際 − 預測。</div>")
        note = "逐段前推重算：每段只用之前的數據預測，比例也只用之前已完結的段估計。"
    return (f"<div class='fy-hist {'day' if '實際高' in head else ''}'><h3>📜 過去 {len(acc['recent'])} 次預測</h3><div class='fy-rate'>{rate}</div>"
            f"<table>{head}{body}</table>{legend}<div class='fy-note'>{note}</div></div>")


def _fy_period_card(kind, per, fc, fired, today_label, waiting=None, acc=None, day=None, symbol=None):
    icon, title, css = PERIOD_TITLE[kind]
    dates = _fy_period_dates(kind, day)
    if kind == "day" and not per and today_label.startswith("下一個交易日"):      # 休市日顯示的是下一個交易日
        title = "下個交易日"
    if per:
        done = (f"已收市 {per['sessions_done']}／{per['sessions']} 個交易日" if kind != "day" else "日市＋當晚夜市")
        sub = f"{done}" + ("・🏁 已結束" if per["over"] else "")
    else:
        sub = today_label
    html = [f"<div class='fy-card {css}'><h2>{icon} {title}"
            + (f" <span class='fy-date'>{esc(dates)}</span>" if dates else "") + f"</h2><div class='fy-sub'>{esc(sub)}</div>"]
    if fc:
        html.append(f"<div>🔮 預測波幅</div><div class='fy-big'>{_n(fc['range'])} 點</div>"
                    f"<div class='fy-band'>📐 預計範圍 {_n(fc['lo'])}–{_n(fc['hi'])} 點（十次有八次落在這裡）</div>")
        if fc.get("high") is not None:
            html.append(f"<div class='fy-row'><span>🎯 預測高位</span><b>{_n(fc['high'])}</b></div>"
                        + (f"<div class='fy-band'>📐 預計範圍 {_n(fc['high_lo'])}–{_n(fc['high_hi'])}</div>" if fc.get("high_lo") is not None else "")
                        + f"<div class='fy-row'><span>🎯 預測低位</span><b>{_n(fc['low'])}</b></div>"
                        + (f"<div class='fy-band'>📐 預計範圍 {_n(fc['low_lo'])}–{_n(fc['low_hi'])}（{HL_BAND_ZH if kind == 'day' else '按過去極端比例，每邊約 95%'}）</div>" if fc.get("low_lo") is not None else ""))
        rl = fc.get("roll")                                               # [R124] 本週／本月：邊走邊改的最新預測
        if rl and per:
            done_zh = f"已收市 {per['sessions_done']}／{per['sessions']} 個交易日"
            if rl.get("done"):
                html.append(f"<div class='fy-row'><span>🔄 最新預測</span><b>🏁 已結束：高 {_n(rl['high'])}／低 {_n(rl['low'])}</b></div>")
            else:
                html.append(f"<div class='fy-row'><span>🔄 最新預測高位（{done_zh}）</span><b>{_n(rl['high'])}</b></div>"
                            f"<div class='fy-band'>📐 更新後範圍 {_n(rl['high_lo'])}–{_n(rl['high_hi'])}</div>"
                            f"<div class='fy-row'><span>🔄 最新預測低位</span><b>{_n(rl['low'])}</b></div>"
                            f"<div class='fy-band'>📐 更新後範圍 {_n(rl['low_lo'])}–{_n(rl['low_hi'])}</div>")
            rm = fc.get("roll_mid")
            html.append("<div class='fy-note'>🔄 最新預測 = 已出現的高／低，加上「現價 ± 剩餘日子的預測波幅 × 過去比例」；每包 K 線更新，"
                        "範圍隨日子過去收窄。上面「預測高位／低位」是段首定一次的原始預測，過去 7 次表按它計分。"
                        + (f"過去各段走到一半時，最新預測的範圍平均寬 {rm['width']:,} 點、高低都中 {rm['hit_rate']}%"
                           f"（高位平均差 {_n(rm['mae_high'])}、低位 {_n(rm['mae_low'])} 點）。" if rm else "") + "</div>")
        rc = (acc or {}).get("recent_ranges") if kind == "day" else None             # [R176] 預測對比近期實際波幅
        if rc and fc.get("range"):
            chg = (fc["range"] / rc["r22"] - 1) * 100 if rc["r22"] else 0
            html.append(f"<div class='fy-band'>📊 對比：昨日實際 {_n(rc['r1'])}、5 日平均 {_n(rc['r5'])}、22 日平均 {_n(rc['r22'])} 點"
                        f" → 預測{'高' if chg >= 0 else '低'}過 22 日平均 {abs(chg):.0f}%"
                        + ("（波幅擴大中）" if chg >= 15 else "（波幅收窄中）" if chg <= -15 else "（同近月差不多）") + "</div>")
        html.append(_fy_touch_html(kind, fc, per, acc))
    if per:
        used = per["range"] / fc["range"] * 100 if fc and fc.get("range") else None
        html.append(f"<div class='fy-row'><span>📏 已走</span><b>{_n(per['range'])} 點"
                    + (f"（{used:.0f}%）" if used is not None else "") + "</b></div>")
        if used is not None:
            html.append(f"<div class='fy-bar'><div style='width:{min(used, 100):.0f}%'></div></div>")
        html.append(f"<div class='fy-row'><span>⬆️ 目前高位</span><b>{_n(per['high']['ext'])}</b></div>"
                    f"<div class='fy-row'><span>⬇️ 目前低位</span><b>{_n(per['low']['ext'])}</b></div>")
        for side, head in (("high", "⬆️ 高位已出現了嗎？"), ("low", "⬇️ 低位已出現了嗎？")):
            lines = _fy_signal_lines(kind, per, side, fired, symbol)
            html.append(f"<div class='fy-side'><h3>{head}</h3>"
                        + "".join(f"<div class='fy-sig'>{esc(x)}</div>" for x in lines) + "</div>")
    elif waiting:
        html.append(f"<div class='fy-note'>{esc(waiting)}</div>")
    html.append(_fy_history(kind, acc))
    if kind == "week":
        html.append("<div class='fy-note'>週預測 = 第一天預測 × √交易日數（按過去數據校準）。</div>")
    elif kind == "month":
        html.append("<div class='fy-note'>月預測同理；月的樣本少，結果僅供參考。</div>")
    html.append("</div>")
    return "".join(html)


def _n2(v):
    return "—" if v is None else f"{v:.2f}"


MONEY_SELL = {                                  # [R107] 方向一合成回測摘要（vol_premium.py，2024-05 至 2026-10，125 週，每腳成本 4 點）
    "status": "📊 真實數據 1 年：每週沽 1σ 勒式 +55 點、84% 週賺・利潤集中在 2026 上半年",
    "lines": [
        "📊 VHSI 平均 22.9%，實際波動約 19.5%：市場長期高估波幅，賣方有優勢。",
        "💵 每週沽價平跨式：平均 +86 點、68% 週數賺；但最差一週 −2,096 點（2024 年 9 月救市急升），2024 年整體虧。",
        f"🎯 只在 VHSI ÷ 預測 ≥ {VHSI_SELL_RATIO} 時賣（約四週一次，37 週）：跨式平均 +188 點、最差 −597；"
        "鐵鷹（1σ 沽、2σ 買保護）平均 +69 點、最差 −362，三年每年都賺。",
        "🧭 前半段挑門檻、後半段測試（28 週）：四種賣法平均都賺。",
        "📊 [R117] 真實數據（港交所週期權結算價與 IV，2025-10 至 2026-10，51 週）：價平 IV 平均 18.3%，比 VHSI 低 15%、"
        "幾乎等於風揚陣預測；每週沽價平跨式 +63 點（61% 週賺、最差 −825），沽 1σ 勒式 +55 點（84% 週賺、最差 −472、t 2.85），"
        "鐵鷹 +17；月期權跨式每月 −127。利潤集中在 2026 年 1 至 5 月，2025 年第四季與 2026 年下半年跨式都虧。",
        "⚠️ 「VHSI ÷ 預測 ≥ 1.2 才賣」在真實數據上對跨式沒幫助（+5），對鐵鷹略好（+27）；週期權 IV 對預測的比值也沒有預測力。"
        "港交所只保留 12 個月報告，之後每週自動續抓，累積到 2 年再定。",
        "📘 實際操作規則（每週五 16:30 後沽下週到期 1σ 勒式、持有到期、不對沖；變體與資金建議）：research/hsi_futures_range/STRANGLE_1SIGMA.md。",
    ],
}


MONEY_FADE_US = {                               # [R134] 方向二在 ES 的回測摘要（research/us_futures/fade_us.py，2018-07 至 2026-10，15 分 K，成本 0.75 點）
    "status": "❌ 回測不賺錢・不建議用（與恒指相同）",
    "lines": [
        "📉 交易日（2,000 天）：A／B／C 之後反向做，每筆 −1.4 至 +0.3 點（扣 0.75 點成本），高位沽空全部虧，低位買入約等於零；"
        "C 16:00 反向做最差（每筆 −1.4 點、t −6）：RTH 收市後最後一小時幾乎不動，權利金般的小利潤蓋不過成本。",
        "🔍 原因與恒指一樣：「頂底已現」判斷很準（B 約 96%），但通知時價格已離極值約 36 點（半個 R̂），之後升跌各半。",
        "🗓️ 週（424 週）：高位沽空全部虧（A −10 點、B −4 點）；低位買入 C 第 4 天 +2.8 點、B +1.0 點（t < 1，等於零），"
        "而且同時間無條件買入也賺——是美股長期向上的功勞，不是訊號。",
        "🎯 前半段挑最好的參數（每筆 +2 至 +12 點），後半段大多變負或與基準無異：過度擬合。",
        "👉 用法同恒指：「不追」提示——高位已現不再追買、低位已現不再追沽。",
        "🐍 蛇蟠陣在 ES／NQ 沒有優勢（usa500_range／nas100_range），所以恒指那套「訊號＋跟蛇」在美股沒有基礎，未測。",
    ],
}


MONEY_FADE = {                                  # 方向二回測摘要（fade_pnl.py，2023-12 至 2026-10，15 分 K）
    "status": "❌ 回測不賺錢・不建議用",
    "lines": [
        "📉 交易日：A／B／C 之後反向做，不扣成本每筆 −4 至 +7 點（t 值都 < 1，等於零）；扣 3 點成本後幾乎全虧。",
        "🔍 原因：「頂底已現」判斷很準（B 約 96%），但通知時價格已離高位約 230 點，之後升跌各半——頂已見不代表會回頭。",
        "🎯 前半段挑最好的參數（每筆 +15 至 +35 點），後半段六組有五組變負：過度擬合。",
        "🗓️ 週：沽空邊後半段有賺，但同時間無條件沽空也賺，部分組合賺更多——功勞是那段時間恒指偏弱，不是訊號。",
        "👉 用法改為「不追」提示：高位已現就不要再追買，低位已現就不要再追沽。",
        "📌 另測：預先在預測高位掛沽、預測低位掛買，止蝕放在預計範圍外邊——止蝕率只有約一成，"
        "但每筆平均約 0（範圍說明價格大概不會去哪，不會說它會去哪），要配合 🐍 蛇蟠陣判斷方向。",
        "🐍 再測：蛇蟠陣做多才在預測低位買、做空才在預測高位沽——每筆 −12.5 點、RRR 0.90，仍然不賺；"
        "蛇的優勢在持倉多日追趨勢，每天收市平倉就拿不到。",
        "🐍 跟蛇持倉多日、週預計範圍止蝕（20 組）：都跑不贏蛇本身（每筆約 +76 點）；週止蝕平均離約 1,300 點，"
        "蛇自己的反手先到，幾乎用不上。只有「週目標止賺」前後半段都賺，未顯著。",
        "🐍 改用日預計範圍（九成）止蝕：略好過蛇本身（每筆 +81 點）；加週目標止賺最穩——回撤最小、"
        "前後半段和三年都賺（t 1.34，未顯著），建議先紙上交易。",
        "🎯 預測高低位都出現後才入、1:2 RRR：只有 9% 日子出現、約 40 筆；跟蛇每筆 +56 點（好過開市就入），"
        "但樣本太少、不及蛇本身，反向回歸則虧。",
        "📶 訊號版（「高位已出現」「低位已出現」都亮後才入、跟蛇、1:2）：🅰️ 耗盡回落每筆 +122 點、三年都賺"
        "（t 1.33，後半段轉負，未顯著）；🅱️ 機率法 +44 點。建議與蛇本身並排紙上交易。",
        "📐 R 測試（Futu 3 年＋HK50 差價合約 4 年）：訊號＋跟蛇幾乎每個 R 都正期望值；最穩是 🅱️＋跟蛇＋3R 止賺"
        "（每筆 +0.10R 至 +0.13R、RRR 2.3 至 2.7、勝率約 35%），R 再大目標很少碰到，期望值不再增加。",
    ],
}


def _strangle_plan(data, symbol=None, now=None):
    """[R135] 方向一實際操作的數字：操作日、到期日、交易日數、遠期價、IV、σ點、建議行使價、變體行使價。"""
    m = futu_market(symbol)
    us = m["key"] == "US"
    now = now or datetime.now(timezone.utc)
    local = now.astimezone(m["tz"])
    cal = data.get("calendar") or {}
    today = local.strftime("%Y-%m-%d")
    d = datetime.strptime(today, "%Y-%m-%d")

    def week_days(any_day):
        start = any_day - timedelta(days=any_day.weekday())
        return [x for x in (start + timedelta(days=i) for i in range(5)) if futu_trading_day(x.strftime("%Y-%m-%d"), cal)]
    this_week = week_days(d)
    cut = "16:30" if not us else "16:15"                                  # 恒指日市收市 16:30；ES 期權週五 16:15 ET 到期
    op = this_week[-1] if this_week else None                           # 週末時 op 在今天之前：仍是這一輪的操作日（操作時段）
    if op is None:
        op = (week_days(d + timedelta(days=7)) or [None])[-1]
    if op is None:
        return None
    expiry_week = week_days(op + timedelta(days=7))
    if not expiry_week:
        return None
    # [R136] 操作時段 = 操作日收市後，到到期週第一個交易日開市前（HK 09:15；US 前一天 18:00 ET）；過了就輪到下週
    hhmm = local.strftime("%H:%M")
    first = expiry_week[0]
    win_end = (first.strftime("%Y-%m-%d") + " 09:15") if not us else ((first - timedelta(days=1)).strftime("%Y-%m-%d") + " 18:00")
    now_key = today + " " + hhmm
    if now_key >= win_end:
        op = expiry_week[-1]
        expiry_week = week_days(op + timedelta(days=7))
        if not expiry_week:
            return None
        phase = "upcoming"
    elif now_key >= op.strftime("%Y-%m-%d") + " " + cut:
        phase = "window"
    else:
        phase = "today" if op.strftime("%Y-%m-%d") == today else "upcoming"
    expiry, n = expiry_week[-1], len(expiry_week)
    five = data.get("latest_5m") or {}
    rows = data.get("rows") or []
    F = to_float(five.get("close")) or (to_float(rows[-1].get("close")) if rows and isinstance(rows[-1], dict) else None)
    ivc = data.get("iv_compare") or {}
    fc = data.get("forecast") or {}
    har_vol = ivc.get("har_vol") or ((fc["range"] / RANGE_TO_SIGMA / fc["ref_close"] * math.sqrt(252) * 100)
                                     if fc.get("range") and fc.get("ref_close") else None)
    iv = ivc.get("iv") if (not us and ivc.get("iv") and ivc.get("fresh")) else None     # [R178] 呢個係恒指期權，美股頁唔用
    iv_src = "Futu 週期權價平 IV" if iv else ("風揚陣預測（年化）代替，開倉時以券商報價為準" if har_vol else None)
    term = data.get("iv_term") or {}
    t_row = next((r for r in term.get("rows") or [] if r["expiry"] == expiry.strftime("%Y-%m-%d")), None)
    if t_row and term.get("fresh"):                                      # [R178] 同到期日嘅真實 IV 優先
        iv, iv_src = t_row["iv"], f"{m.get('iv_src_zh') or '期權'}，價平行使價 {_n(t_row['strike'])}"
        ivc = {**ivc, "expiry": t_row["expiry"]}
    vol = iv or har_vol
    step = m.get("step") or (25 if us else 50)                          # [R158] ES 25、NQ 100、恒指 50
    out = {"op": op.strftime("%Y-%m-%d"), "op_is_today": phase == "today", "phase": phase, "today": today, "win_end": win_end,
           "cut": cut, "expiry": expiry.strftime("%Y-%m-%d"),
           "n": n, "F": F, "iv": iv, "iv_expiry": ivc.get("expiry") if iv else None, "har_vol": har_vol, "vol": vol, "vol_src": iv_src, "step": step}
    if F and vol:
        sig = vol / 100 * math.sqrt(n / 252) * F
        out.update(sigma=sig, put_raw=F - sig, call_raw=F + sig,
                   put=int(math.floor((F - sig) / step) * step), call=int(math.ceil((F + sig) / step) * step))
        out["prem"] = _strangle_premium(term, out["expiry"], out["put"], out["call"], F,
                                        t_row["days"] if t_row else n)              # [R194] 合計權利金
    cal_w = ((data.get("accuracy") or {}).get("week") or {}).get("cal")
    if cal_w and fc.get("range") and fc.get("ref_close"):              # 變體：下週預測範圍的九成邊（5%／95% 分位）
        lv = _hl_levels(fc["ref_close"], fc["range"] * math.sqrt(n) * _period_ratio(symbol, "week")[1], cal_w["ups"], cal_w["downs"], 0.05)
        out.update(alt_put=int(math.floor(lv["low_lo"] / step) * step), alt_call=int(math.ceil(lv["high_hi"] / step) * step))
    if cal_w and cal_w.get("closes") and F and fc.get("range") and out.get("put"):        # [R177] 兩腳的機率（同週卡價位機率表）
        big_r = fc["range"] * math.sqrt(n)
        out["prob"] = _strangle_probs(F, big_r, cal_w, out["put"], out["call"])
        if out.get("alt_put"):
            out["prob_alt"] = _strangle_probs(F, big_r, cal_w, out["alt_put"], out["alt_call"])
    # [R180] 補做：上週五因風控閘（緩衝）冇開倉，到期週頭兩個交易日緩衝回升 → 沽本週到期嗰個系列，
    # 至少剩 3 個交易日；權利金閘按剩餘日數縮細（80 × √(剩餘交易日 ÷ 5)）。research/hsi_futures_range/iv_timing/
    if phase == "upcoming" and this_week and today in [x.strftime("%Y-%m-%d") for x in this_week[:2]]:
        mk_exp = this_week[-1].strftime("%Y-%m-%d")
        n_mk = sum(1 for x in this_week if x.strftime("%Y-%m-%d") > today)
        if n_mk >= MAKEUP_MIN_DAYS and F:
            mk_row = next((r for r in term.get("rows") or [] if r["expiry"] == mk_exp), None) if term.get("fresh") else None
            mk_vol = mk_row["iv"] if mk_row else har_vol
            mk = {"expiry": mk_exp, "n": n_mk, "gate": round(PREMIUM_GATE * math.sqrt(n_mk / 5)), "vol": mk_vol,
                  "vol_src": (f"{m.get('iv_src_zh') or '期權'}本週到期價平 IV" if mk_row else "風揚陣預測（年化）代替")}
            if mk_vol:
                sig_mk = mk_vol / 100 * math.sqrt(n_mk / 252) * F
                mk.update(sigma=sig_mk, put=int(math.floor((F - sig_mk) / step) * step), call=int(math.ceil((F + sig_mk) / step) * step))
                mk["prem"] = _strangle_premium(term, mk_exp, mk["put"], mk["call"], F, n_mk)   # [R194]
            out["makeup"] = mk
    return out


PREMIUM_GATE = 80                                # [R179] 方向一權利金閘（點）
MAKEUP_MIN_DAYS = 3                              # [R180] 補做至少剩幾個交易日


def _strangle_probs(ref, big_r, cal, put, call):
    """[R177] 方向一兩腳：按過去各週（高−段首昨收）÷R̂、（段首昨收−低）÷R̂、（週收−段首昨收）÷R̂ 的分佈，
    以開倉價 ref 與到期週預測波幅 big_r（= 日 R̂ × √交易日數）換算：週內碰到 Put／Call 行使價的機率、
    到期收在兩腳之間的機率、平均賠付點數（週收當結算價；恒指實際用 EAS 平均價，會略低）。"""
    ups, downs, closes = cal["ups"], cal["downs"], cal["closes"]
    lo_c, hi_c = (put - ref) / big_r, (call - ref) / big_r
    pays = [max(0.0, put - (ref + c * big_r)) + max(0.0, ref + c * big_r - call) for c in closes]
    return {"put": put, "call": call, "n": len(closes), "ref": ref, "big_r": round(big_r),
            "touch_put": round(_share_ge(downs, (ref - put) / big_r) * 100),
            "touch_call": round(_share_ge(ups, (call - ref) / big_r) * 100),
            "inside": round(sum(1 for c in closes if lo_c < c < hi_c) / len(closes) * 100),
            "pay_avg": round(sum(pays) / len(pays)), "pay_p90": round(_quantile(sorted(pays), 0.9))}


def _strangle_premium(term, expiry, put, call, F, days):
    """[R194] 方向一兩腳嘅合計權利金（中間價）。有買賣價（兩邊都 > 0）就用報價中間價；
    冇（行使價唔喺 iv_push 採集範圍，或者冇莊家）→ 估：遠期價用同到期日 Put-Call 平價（K + C − P 中位數，冇就用 F），
    由同類型、最近有買賣價嘅行使價中間價反推波幅（Black-76，r = 0，T = 交易日 ÷ 252），再套落目標行使價，標「估」。
    （富途自己嘅 IV 同中間價對唔齊，所以唔直接用。）冇報價 → None。"""
    if not term or not put or not call:
        return None
    T = max(days, 1) / 252

    def mid(q):
        return (q["bid"] + q["ask"]) / 2 if q.get("bid") and q.get("ask") and q["ask"] >= q["bid"] > 0 else None
    qs = [dict(q, mid=mid(q)) for q in term.get("quotes") or [] if q["expiry"] == expiry]
    pairs = {}
    for q in qs:
        if q["mid"]:
            pairs.setdefault(q["strike"], {})[q["type"]] = q["mid"]
    par = sorted(k + v["C"] - v["P"] for k, v in pairs.items() if "C" in v and "P" in v)
    fwd = par[len(par) // 2] if par else F
    if not fwd:
        return None

    def implied(price, k, call):
        lo, hi = 0.01, 3.0
        if price <= _dz_bs(fwd, k, T, lo, call) or price >= _dz_bs(fwd, k, T, hi, call):
            return None
        for _ in range(60):
            m_ = (lo + hi) / 2
            lo, hi = (m_, hi) if _dz_bs(fwd, k, T, m_, call) < price else (lo, m_)
        return (lo + hi) / 2
    legs = {}
    for typ, k in (("P", put), ("C", call)):
        same = [q for q in qs if q["type"] == typ and q["mid"]]
        q = next((x for x in same if x["strike"] == k), None)
        if q:
            legs[typ] = {"strike": k, "mid": q["mid"], "bid": q["bid"], "ask": q["ask"], "est": False}
            continue
        for near in sorted(same, key=lambda x: abs(x["strike"] - k)):
            vol = implied(near["mid"], near["strike"], typ == "C")
            if vol:
                legs[typ] = {"strike": k, "mid": _dz_bs(fwd, k, T, vol, typ == "C"), "est": True,
                             "iv": vol * 100, "iv_strike": near["strike"]}
                break
        else:
            return None
    return {"put": legs["P"], "call": legs["C"], "total": legs["P"]["mid"] + legs["C"]["mid"], "fwd": fwd,
            "est": legs["P"]["est"] or legs["C"]["est"], "age": term.get("age"), "fresh": term.get("fresh")}


def _fy_premium_html(pm, gate):
    """[R194] 第 4 步：現在合計權利金幾多點，夠唔夠閘。"""
    if not pm:
        return "現在合計權利金：未有期權報價（要 futu/iv_push.py 推 IV）"

    def leg(x, name):
        if x["est"]:
            return (f"{name} {_n(x['strike'])} ≈ {x['mid']:.0f} 點<span class='fy-band'>（估：呢個行使價冇報價，用 {_n(x['iv_strike'])} "
                    f"{name} 中間價反推波幅 {x['iv']:.1f}% 計）</span>")
        return f"{name} {_n(x['strike'])} {x['mid']:.1f} 點（買 {x['bid']:g}／賣 {x['ask']:g}）"
    total = pm["total"]
    ok = total >= gate
    verdict = (f"✅ 夠 {gate} 點，可以沽" if ok else f"❌ 少過 {gate} 點，這週不沽") + ("（含估算：價外 Put 實際通常貴少少、價外 Call 平少少；落單前以券商中間價為準）" if pm["est"] else "")
    age = pm.get("age")
    when = (f"{countdown_text(age)} 前報價" if age is not None else "報價時間不明") + ("" if pm.get("fresh") else "・⚠️ 舊報價")
    return (f"現在合計權利金（中間價）{'≈ ' if pm['est'] else ''}<b>{total:.0f} 點</b> ＝ {leg(pm['put'], 'Put')} ＋ {leg(pm['call'], 'Call')}"
            f"（{esc(when)}）→ <b>{verdict}</b>")


def _fy_iv_term_html(data, symbol, p):
    """[R178] 操作箱內：本週／下週／月尾期權價平 IV 對風揚陣預測（年化），到期 1σ 點數；方向一用嘅到期日標 ✓。"""
    term = data.get("iv_term")
    m = futu_market(symbol)
    if not term:
        return ("<div class='fy-note'>📈 未有期權 IV：喺跑 OpenD 嘅電腦開 <code>python iv_push.py</code>"
                "（futu/iv_push.py，每 30 分鐘推本週／下週／月尾各 10 檔）。</div>")
    har = (p or {}).get("har_vol")
    exp_plan = (p or {}).get("expiry")
    age = term.get("age")
    age_txt = (f"{countdown_text(age)} 前更新" if age is not None else "—") + ("" if term.get("fresh") else "・⚠️ 舊數據，未用嚟計")
    body = ""
    for i, r in enumerate(term["rows"]):
        ratio = r["iv"] / har if har else None
        mark = " ✓ 方向一用" if r["expiry"] == exp_plan else ""
        lab = ("本週", "下週", "月尾")[i] if len(term["rows"]) == 3 else ""
        body += (f"<tr{' class=fy-ref' if mark else ''}><td>{lab} {esc(_day_label(r['expiry']))}{mark}</td><td>{r['days']}</td>"
                 f"<td>{_n(r['strike'])}</td><td><b>{r['iv']:.1f}%</b></td>"
                 f"<td>{'—' if ratio is None else f'{ratio:.2f}'}</td><td>±{_n(r['sigma'])}</td></tr>")
    rows = term["rows"]
    remark = ""
    if len(rows) >= 2 and rows[0]["iv"] - rows[1]["iv"] >= 2:
        remark = f"本週 IV 比下週高 {rows[0]['iv'] - rows[1]['iv']:.1f} 個百分點：市場預期今個星期波動大啲（有事件或臨近到期）。"
    elif len(rows) >= 2 and rows[1]["iv"] - rows[0]["iv"] >= 2:
        remark = f"下週 IV 比本週高 {rows[1]['iv'] - rows[0]['iv']:.1f} 個百分點：市場預期下週有事件。"
    return ("<div class='fy-howto-iv'><b>📈 期權價平 IV</b>（" + esc(m.get("iv_src_zh") or "期權") + "，標的 "
            + f"{_n(term['spot'])}，{esc(age_txt)}）"
            "<table class='fy-ttable'><tr><th>到期日</th><th>交易日（由今日計）</th><th>價平</th><th>IV</th><th>÷ 預測</th><th>今日至到期 1σ（點）</th></tr>"
            + body + "</table>"
            + "<div class='fy-band'>÷ 預測 = 期權 IV ÷ 風揚陣預測（年化 " + ("—" if not har else f"{har:.1f}%")
            + "）：大過 1 即係期權貴過預測，對沽方有利。今日至到期 1σ = IV × √(交易日 ÷ 252) × 標的現價；下面第 2 步嘅 σ點按到期週交易日計（開倉日起），所以細啲。" + esc(remark) + "</div></div>")


def _fy_howto(data, symbol=None, now=None):
    """[R135] 📘 方向一實際操作：橫向箱，告訴使用者這週該做什麼（配今天的數字）。"""
    m = futu_market(symbol)
    us = m["key"] == "US"
    p = _strangle_plan(data, symbol, now)
    if not p:
        return ""
    unit = m.get("pt_zh") or ("US$50" if us else "HK$50")
    inst = m.get("opt_zh") or ("ES 週期權（週五到期，每點 US$50）" if us else "恒指週期權（HSIWO，每點 HK$50）")
    short = m.get("short") or ("ES" if us else "恒指")
    today_txt = f"今天 {esc(_day_label(p['today']))}"
    if p["phase"] == "today":
        status = f"✅ {today_txt} 就是操作日：{p['cut']} 收市後照下面做（沽 {esc(_day_label(p['expiry']))} 到期的那個系列）"
    elif p["phase"] == "window":
        status = (f"✅ 操作時段（{esc(_day_label(p['op']))} {p['cut']} 收市後 至 {esc(_day_label(p['win_end'][:10]))} {p['win_end'][11:]} 開市前）："
                  f"{today_txt}，現在可以沽 {esc(_day_label(p['expiry']))} 到期的那個系列")
    else:
        status = (f"⏰ {today_txt}；下次操作 {esc(_day_label(p['op']))} {p['cut']} 收市後（沽 {esc(_day_label(p['expiry']))} 到期的那個系列）")
    f_txt = f"{_n(p['F'])}（{'即月期貨現價' if p['F'] else '—'}）" if p["F"] else "— 等 5 分 K"
    if p["iv"]:
        iv_txt = f"價平 IV <b>{p['iv']:.1f}%</b>（{esc(p['vol_src'])}，{esc(p['iv_expiry'] or '')} 到期）"
    elif p["vol"]:
        iv_txt = f"價平 IV 未有即時報價 → 先用{esc(p['vol_src'])} <b>{p['vol']:.1f}%</b>"
    else:
        iv_txt = "價平 IV：從券商取（Call、Put 平均）"
    if p.get("sigma"):
        sig_txt = (f"{p['vol'] / 100:.3f} × √({p['n']}/252) × {_n(p['F'])} = <b>{_n(p['sigma'])} 點</b>")
        strike_txt = (f"Put：{_n(p['F'])} − {_n(p['sigma'])} = {_n(p['put_raw'])} → 往下取 <b>{_n(p['put'])}</b>；"
                      f"Call：{_n(p['F'])} + {_n(p['sigma'])} = {_n(p['call_raw'])} → 往上取 <b>{_n(p['call'])}</b>"
                      f"（行使價間距 {p['step']} 點，取最近有掛牌的）")
        sell_txt = f"沽 1 張 Put <b>{_n(p['put'])}</b> ＋ 1 張 Call <b>{_n(p['call'])}</b>（{esc(_day_label(p['expiry']))} 到期）"
        hold_txt = (f"結算價在 {_n(p['put'])}–{_n(p['call'])} 之間 = 全收權利金；出了範圍每點賠 {unit}。")
    else:
        sig_txt = strike_txt = sell_txt = hold_txt = "等有現價與 IV 才算得出"
    pr = p.get("prob")
    prob_html = ""
    if pr:
        def _pl(x, tag):
            return (f"{tag} Put {_n(x['put'])}／Call {_n(x['call'])}：週內碰到 Put <b>{x['touch_put']}%</b>、碰到 Call <b>{x['touch_call']}%</b>；"
                    f"到期收在兩腳之間 <b>{x['inside']}%</b>；平均賠付 {_n(x['pay_avg'])} 點"
                    + (f"（十次有一次 ≥ {_n(x['pay_p90'])} 點）" if x["pay_p90"] > 0 else "（超過九成週唔使賠）"))
        prob_html = ("<div class='fy-howto-prob'>🎲 <b>按同一套數據</b>（過去 " + str(pr["n"]) + " 週「高／低／收離段首昨收幾多個預測波幅」，"
                     f"換算現價 {_n(pr['ref'])}、到期週預測波幅 {_n(pr['big_r'])} 點）：<br>"
                     + _pl(pr, "1σ") + (f"<br>{_pl(p['prob_alt'], '變體')}" if p.get("prob_alt") else "")
                     + "<br><span class='fy-band'>碰到 ≠ 蝕錢：碰到之後可以返回；到期收在兩腳之間就全收權利金。"
                       + ("平均賠付 + 8 點成本低過收到嘅權利金先有優勢。週收當結算價。" if us else
                        "平均賠付 + 8 點成本低過收到嘅權利金（目標 ≥ 80 點）先有優勢。週收當結算價，恒指實際結算用 EAS 平均價（會略低）。")
                     + "只係統計估計，唔係期權隱含機率。</span></div>")
    mk = p.get("makeup")
    mk_html = ""
    if mk:
        legs = (f"沽 1 張 Put <b>{_n(mk['put'])}</b> ＋ 1 張 Call <b>{_n(mk['call'])}</b>（{esc(_day_label(mk['expiry']))} 到期；"
                f"σ點 = {mk['vol'] / 100:.3f} × √({mk['n']}/252) × {_n(p['F'])} = {_n(mk['sigma'])}，{esc(mk['vol_src'])}）"
                if mk.get("put") else "等有現價與 IV 才算得出")
        mk_html = ("<div class='fy-howto-makeup'>🔁 <b>補做（只限上週五因風控閘冇開倉）</b>：今日 " + esc(_day_label(p["today"]))
                   + f" 收市前後，如果緩衝已回升到 HK$150,000 以上而且高過 RISK_LADDER Ⓑ 線，可以{legs}。"
                   f"<br>權利金閘按剩餘日數縮細：合計少於 <b>{mk['gate']} 點</b>（= {PREMIUM_GATE} × √({mk['n']}÷5)）唔做。"
                   + (f"<br>{_fy_premium_html(mk.get('prem'), mk['gate'])}。" if mk.get("put") else "") +
                   "<span class='fy-band'>真實 52 週回測：週一入場每週 +29、週二 +39（上週五入 +54），最差一週細好多；"
                   "上週五已經開咗倉就唔好再沽（唔加倉）。research/hsi_futures_range/iv_timing/</span></div>")
    alt = (f"📎 變體（更穩，回測 +39 點／週、96% 週賺、最差 −144）：行使價改用下週預測範圍的九成邊 Put <b>{_n(p['alt_put'])}</b>／Call <b>{_n(p['alt_call'])}</b>。"
           if p.get("alt_put") else "")
    head = (f"📘 方向一實際操作：每週沽 {short} 週期權 1σ 勒式（做法同恒指，{short} 未回測）" if us else "📘 方向一實際操作：每週沽恒指週期權 1σ 勒式")
    sub = (f"恒指真實數據 51 週：每週 +55 點、84% 週賺、最差一週 −472 點、t 2.85；{short} 要先用 CME 結算價重跑回測。統計估計，不是交易建議；先紙上交易。" if us else
           "真實結算價回測 51 週（2025-10 至 2026-09）：每週 +55 點、84% 週賺、最差一週 −472 點、最大回撤 472、t 2.85。統計估計，不是交易建議；先紙上交易。")
    steps = [
        f"<b>第 1 步 查兩個數</b>：{esc(_day_label(p['expiry']))} 到期的{inst}的價平 IV（Call、Put 平均）與遠期價 F（≈ 即月期貨價）。"
        f"現在：F ≈ <b>{f_txt}</b>；{iv_txt}。",
        f"<b>第 2 步 算 σ點</b> ＝ IV × √(到期前交易日數 ÷ 252) × F。到期週有 {p['n']} 個交易日 → {sig_txt}。",
        f"<b>第 3 步 定行使價</b>：{strike_txt}。",
        f"<b>第 4 步 沽出</b>：{sell_txt}。合計權利金（中間價）<b>少於 {PREMIUM_GATE} 點這週不沽</b>（R179：IV 低、權利金少的週最差，research/hsi_futures_range/iv_decide/）；回測平均 119 點。"
        + (f"<br>{_fy_premium_html(p.get('prem'), PREMIUM_GATE)}。" if p.get("sigma") else ""),
        f"<b>第 5 步 持有到期</b>：不對沖、不中途平倉、不加倉。{esc(_day_label(p['expiry']))} 現金結算：{hold_txt}",
        f"<b>第 6 步 記錄</b>：到期後記下結算價與淨利（權利金 − 賠付 − 每腳 4 點成本），寫進 research/hsi_futures_range/PAPER_TRADING.md；"
        f"到期當天 {p['cut']} 後開下一週的倉。",
    ]
    note = (f"🛡️ 資金：每張準備 {m.get('cap_zh') or ('US$30,000' if us else 'HK$250,000')} 以上（最差一週 −472 點 = {unit} × 472）；虧損週後下週照常沽 1 張。"
            f"事件週（{m.get('events_zh') or ('聯儲議息、非農、CPI' if us else '聯儲議息、港府預算案')}）可以不沽。挑時機（VHSI ÷ 預測）回測沒有幫助，所以每週都沽。 {alt} "
            f"完整規則：research/hsi_futures_range/STRANGLE_1SIGMA.md")
    return (f"<div class='fy-howto'><h2>{head}</h2><div class='fy-sub'>{sub}</div>"
            f"<div class='fy-howto-status{' today' if p['phase'] in ('today', 'window') else ''}'>{status}</div>"
            + _fy_iv_term_html(data, symbol, p) +
            "<ol class='fy-steps'>" + "".join(f"<li>{x}</li>" for x in steps) + "</ol>" + mk_html + prob_html
            + f"<div class='fy-note'>{note}</div></div>")


def _fy_money(data, symbol=None):
    """[R106] 💰 四個方向：狀態＋今天的數字。全部只是研究，不接下單。[R134] ES 用自己的回測與單位。"""
    fc = data.get("forecast") or {}
    rng = fc.get("range")
    s = data.get("summary") or {}
    ivc = data.get("iv_compare")
    m = futu_market(symbol)
    us = m["key"] == "US"
    cards = []

    def card(icon, title, status, body, css=""):
        cards.append(f"<div class='fy-card {css}'><h2>{icon} {title}</h2><div class='fy-sub'>{status}</div>{body}</div>")

    # 一、賣波幅（期權）  [R107] 用 VHSI 判斷（回測用的就是它），週期權 IV 只作參考
    now_txt = ""
    if us:                                                            # [R134] ES：沒有期權／VIX 餵價，只列做法
        har = (fc["range"] / RANGE_TO_SIGMA / fc["ref_close"] * math.sqrt(252) * 100) if fc.get("range") and fc.get("ref_close") else None
        now_txt = (f"<div class='fy-row'><span>🔮 風揚陣預測（年化）</span><b>{har:.1f}%</b></div>" if har else
                   "<div class='fy-note'>⏳ 等開市前預測。</div>")
        short, ivr = m.get("short", "ES"), m.get("iv_ref", "VIX（CBOE 30 日 IV）")                      # [R158] ES／NQ 文字
        now_txt += f"<div class='fy-note'>➕ 對照用 {ivr}；{ivr[:3]} ÷ 預測明顯高於 1 才考慮賣。{ivr[:3]} 餵價與 {short} 期權結算價未接，未回測。</div>"
        card("💹", "方向一：賣波幅（期權）", f"💡 做法同恒指・{short} 未回測",
             f"<div class='fy-sig'>{short} 期權（週一／三／五到期的週期權，每點 {m.get('pt_zh', 'US$50')}）IV 長期高於實際波幅，沽 1σ 勒式持有到期是恒指真實數據上最穩的賣法"
             f"（每週 +55 點、84% 週賺）；{short} 要先用 CME 結算價重跑同一回測。</div>"
             "<div class='fy-sig'>📘 恒指的實際操作規則：research/hsi_futures_range/STRANGLE_1SIGMA.md（行使價 = 遠期價 ± 價平 IV × √(交易日數 ÷ 252) × 遠期價，"
             "往外取整；不對沖、持有到期）。</div>" + now_txt +
             "<div class='fy-note'>⚠️ 賺小蝕大，要細倉；美股事件週（聯儲議息、非農、CPI）比恒指多，先避開。</div>", "month")
    elif ivc and ivc.get("har_vol"):
        now_txt += f"<div class='fy-row'><span>🔮 風揚陣預測（年化）</span><b>{ivc['har_vol']:.1f}%</b></div>"
        if ivc.get("vhsi"):
            ok = ivc.get("vhsi_ratio") is not None and ivc["vhsi_ratio"] >= VHSI_SELL_RATIO
            now_txt += (f"<div class='fy-row'><span>📈 VHSI（{esc(ivc.get('vhsi_time') or '')}）</span><b>{ivc['vhsi']:.1f}%</b></div>"
                        f"<div class='fy-row'><span>⚖️ VHSI ÷ 預測</span><b>{_n2(ivc.get('vhsi_ratio'))}</b></div>"
                        + (f"<div class='fy-sig'>✅ 達到 {VHSI_SELL_RATIO}：合成回測的賣出條件（真實 1 年數據：對鐵鷹略有幫助、對跨式沒有）</div>" if ok else
                           f"<div class='fy-sig'>⏸️ 未到 {VHSI_SELL_RATIO}：合成回測中這種週不賣（真實數據顯示這個門檻作用不大）</div>"))
        else:
            now_txt += ("<div class='fy-note'>➕ 本地腳本 FUTU_SYMBOLS 加上 HK.800125（VHSI），這裡就會即時判斷賣不賣。</div>")
        if ivc.get("iv") is not None:
            now_txt += (f"<div class='fy-row'><span>🎟️ 週期權價平 IV（{esc(ivc.get('expiry') or '')} 到期）</span>"
                        f"<b>{ivc['iv']:.1f}%{'' if ivc.get('fresh') else '（休市，舊報價）'}</b></div>")
    else:
        now_txt = "<div class='fy-note'>⏳ 等開市前預測與 Futu 數據。</div>"
    body = "".join(f"<div class='fy-sig'>{esc(x)}</div>" for x in MONEY_SELL["lines"])
    if not us:
        card("💹", "方向一：賣波幅（期權）", MONEY_SELL["status"],
         "<div class='fy-sig'>期權價格裡有市場預期的波幅（IV）。IV 長期高於實際波幅，賣期權就能賺這個差價；"
         "VHSI 明顯高於風揚陣預測才賣。</div>" + body + now_txt +
         "<div class='fy-note'>⚠️ 賺小蝕大，要細倉、優先用有保護的鐵鷹。合成回測用 VHSI（30 日 IV）代替週期權 IV，"
             "要先用真實週期權報價校準幾星期。詳見 MONEY_REPORT.md。之後跟 ☁️ 雲垂陣共用。</div>", "month")
    # 二、反向做（日內）
    fade = MONEY_FADE_US if us else MONEY_FADE                        # [R134]
    body = "".join(f"<div class='fy-sig'>{esc(x)}</div>" for x in fade["lines"])
    note = ("8 年 15 分 K 回測（Dukascopy USA500 差價合約），每筆扣 0.75 點成本；ES 每點 US$50，小型 MES US$5。"
            "詳見 research/us_futures/fade_us/REPORT.md。" if us else
            "3 年 15 分 K 回測，每筆扣 3 點成本；恒指期貨每點 HK$50，小型恒指 HK$10。詳見 research/hsi_futures_range/MONEY_REPORT.md。")
    card("🔄", "方向二：頂底已現 → 反向做", fade["status"],
         "<div class='fy-sig'>當天（或本週）已走完預測波幅，A／B／C 確認高位或低位已出現 → 在區間邊緣反向做，止蝕放在高（低）位之外。</div>"
         + body + f"<div class='fy-note'>{note}</div>", "week")
    # 三、風險管理
    avg = s.get("avg_range")
    if rng:
        size = f"{avg / rng:.2f} 倍" if avg else "—"
        today = (f"<div class='fy-row'><span>🛡️ 示例止蝕（½ 個預測波幅）</span><b>{_n(rng / 2)} 點</b></div>"
                 f"<div class='fy-row'><span>⚖️ 倉位係數（一年平均 ÷ 今日預測）</span><b>{size}</b></div>")
    else:
        today = ""
    card("🛡️", "方向三：管理風險", "💡 建議・未回測",
         "<div class='fy-sig'>不直接賺錢，但令其他策略更穩：止蝕距離跟預測波幅走（大波幅日放寬、小波幅日收窄）；"
         "倉位按預測波幅調整，令每天風險差不多。</div>" + today +
         ("<div class='fy-note'>ES 每點 US$50、MES US$5：½ 個預測波幅的止蝕以 1 張 MES 計約 US$" + (f"{rng / 2 * 5:,.0f}" if rng else "—") + "。</div>" if us else
          "<div class='fy-note'>之後會接到 🐍 蛇蟠陣：預測高位遠低於通道上軌時，當天突破機會較低，可以不追。</div>"))
    # 四、小波幅日做突破
    past = sorted(r["forecast"] for r in data.get("rows") or [] if r.get("forecast"))
    if rng and past:
        pct = sum(1 for x in past if x <= rng) / len(past) * 100
        flag = "✅ 屬於小波幅日（≤ 20%）" if pct <= 20 else "— 不是小波幅日"
        today = (f"<div class='fy-row'><span>📊 今日預測在一年中的位置</span><b>{pct:.0f}%</b></div>"
                 f"<div class='fy-sig'>{flag}</div>")
    else:
        today = ""
    card("🚀", "方向四：小波幅日做突破", "💡 想法・未回測",
         "<div class='fy-sig'>預測波幅特別小（一年中最低 20%）的日子，之後常有大波動；配合突破策略，突破才追。</div>" + today)
    legend = ("全部是研究，不接下單；方向二做了 ES 盈虧回測，方向一只有恒指真實數據，三、四未回測。下單以券商即時報價為準。" if us else
              "全部是研究，不接下單；方向一、二做了盈虧回測，三、四未回測。下單以券商即時報價為準。")
    return ("<div class='section-header'>💰 怎樣用來賺錢（四個方向）</div>"
            f"<div class='fy-legend'>{legend}</div>"
            + _fy_howto(data, symbol) +                                       # [R135] 方向一實際操作（橫向箱）
            f"<div class='fy-grid'>{''.join(cards)}</div>")


def _fy_paper(data):
    """[R116] 📒 紙上交易：三條策略的持倉、今日訊號、累計與最近交易。"""
    st = data.get("paper")
    price = (data.get("latest_5m") or {}).get("close")
    head = ("<div class='section-header'>📒 紙上交易（三條策略，跟實時 5 分 K 走）</div>"
            "<div class='fy-legend'>回測挑出來的三條，每包 5 分 K 到達時按規則記入市、出場，入市和出場都發 Telegram；"
            f"每筆扣 {PAPER_COST:g} 點成本；只是紀錄，不下單。規則見 research/hsi_futures_range/PAPER_TRADING.md。<br>"
            f"⚡ <b>波幅開閘</b>（R118）：今日 HAR 預測 R̂ ÷ 過去 {PAPER_GATE_LOOKBACK} 日 R̂ 中位 ≥ {PAPER_GATE_TH:g} 就開閘，"
            f"開閘日入市記 {PAPER_GATE_LOTS} 張、其餘 1 張；每條策略「固定 1 張」與「開閘雙倍」兩條帳並記"
            "（回測：🅱️／🅰️ 的利潤集中在開閘日入市的交易、蛇沒有，research/hsi_futures_range/vol_gate/REPORT.md、gate_tilt/REPORT.md）。</div>")
    if not st:
        return head + ("<div class='section'>⏳ 等第一包即月期貨 5 分 K 到達就開始"
                       f"（第一次會先用之前 {PAPER_BOOT_DAYS} 個交易日算出蛇蟠陣的持倉）。</div>")
    cards, sn, sigs = [], st["snake"], data.get("signals") or {}
    day = st.get("day") or {}
    today, lv = day.get("date"), day.get("levels") or {}
    gate_cls = "pos" if lv.get("gate_open") else ("neg" if lv.get("gate_ratio") is not None else "")
    gate_box = (f"<div class='section'><b class='{gate_cls}'>{esc(_paper_gate_text(lv))}</b>"
                + (f"　今日 R̂ {_n(lv.get('range'))} 點／{PAPER_GATE_LOOKBACK} 日中位 {_n(lv.get('rhat_med250'))} 點"
                   if lv.get("gate_ratio") is not None else "")
                + (f"　（{esc(_day_label(today))}）" if today else "") + "</div>")
    for strat, cfg in PAPER_STRATS.items():
        trades = [t for t in st["trades"] if t["strat"] == strat]
        s = _paper_stats(trades)
        if strat == "SNAKE":
            pos, px, since = sn["pos"], sn["px"], sn["entry_time"]
            detail = (f"<div class='fy-row'><span>📏 通道（前 {PAPER_SNAKE_N} 個蛇日高／低）</span><b>{_n(sn['upper'])}／{_n(sn['lower'])}</b></div>"
                      if sn.get("upper") is not None else f"<div class='fy-note'>⏳ 要先有 {PAPER_SNAKE_N} 個完整蛇日才有通道。</div>")
        else:
            tr = st["open"].get(strat) or {}
            pos, px, since = tr.get("side", 0), tr.get("entry_price"), tr.get("entry_time")
            if tr:
                detail = (f"<div class='fy-row'><span>🛡️ 止蝕（九成日範圍邊）</span><b>{_n(tr['stop'])}</b></div>"
                          f"<div class='fy-row'><span>🎯 目標（{cfg['rr']:g}R）</span><b>{_n(tr['target'])}</b></div>")
            else:
                k = cfg["signal"]
                hi, lo = sigs.get(f"day:{today}:high:{k}"), sigs.get(f"day:{today}:low:{k}")
                detail = (f"<div class='fy-sig'>今日訊號：高位已現 {'✅' if hi else '⏳'}　低位已現 {'✅' if lo else '⏳'}"
                          + ("　→ 兩邊都亮，下一根開市跟蛇入市" if hi and lo and strat not in day.get("done", []) else "") + "</div>"
                          + (f"<div class='fy-row'><span>📐 今日止蝕位（做多／做空）</span>"
                             f"<b>{_n(lv.get('low_edge95'))}／{_n(lv.get('high_edge95'))}</b></div>" if lv.get("high_edge95") is not None else ""))
        if pos and px is not None:
            flo = (price - px) * pos if price else None
            lots = (sn.get("lots") if strat == "SNAKE" else (st["open"].get(strat) or {}).get("lots")) or 1
            status = (f"<div class='fy-big'>{PAPER_SIDE_ZH[pos]} <span style='font-size:18px'>{_n(px)}</span>"
                      f" <span style='font-size:13px'>×{lots} 張</span></div>"
                      f"<div class='fy-band'>{esc(_paper_hhmm(since))} 起"
                      + (f"・浮動 <b class='{pnl_class(flo)}'>{flo:+,.0f}</b> 點" + (f"（×{lots} = {flo * lots:+,.0f}）" if lots > 1 else "")
                         if flo is not None else "") + "</div>")
        else:
            status = "<div class='fy-big'>空手</div><div class='fy-band'>等訊號</div>"
        if s["n"]:
            r_txt = f"・{s['R']:+.2f}R" if s.get("R") is not None else ""
            stat = (f"<div class='fy-row'><span>📊 累計（固定 1 張）</span><b>{s['n']} 筆・{s['total']:+,.0f} 點</b></div>"
                    f"<div class='fy-row'><span>每筆／勝率／RRR</span><b>{s['mean']:+,.0f}・{s['win']:.0%}・{_n2(s['rrr'])}</b></div>"
                    f"<div class='fy-row'><span>最大回撤{'／每筆 R' if r_txt else ''}</span><b>{_n(s['dd'])}{r_txt}</b></div>"
                    f"<div class='fy-row'><span>⚡ 開閘雙倍累計／回撤</span><b class='{pnl_class(s['total_tilt'])}'>{s['total_tilt']:+,.0f}</b>"
                    f"<b>／{_n(s['dd_tilt'])}</b></div>"
                    f"<div class='fy-row'><span>開閘日入市 {s['gate_n']} 筆／其餘 {s['n'] - s['gate_n']} 筆（1 張）</span>"
                    f"<b>{s['gate_total']:+,.0f}／{s['rest_total']:+,.0f}</b></div>")
            rows = "".join(f"<tr><td>{esc(_paper_hhmm(t['entry_time']))}</td><td>{PAPER_SIDE_ZH[t['side']]}</td><td>{_n(t['entry_price'])}</td>"
                           f"<td>{_n(t['exit_price'])}</td><td>{esc(t['exit_reason'])}</td>"
                           f"<td class='{pnl_class(t['net'])}'>{t['net']:+,.0f}</td><td>{'⚡2' if (t.get('lots') or 1) > 1 else '1'}</td></tr>"
                           for t in reversed(trades[-5:]))
            stat += (f"<div class='fy-hist'><h3>最近 {min(5, len(trades))} 筆</h3><table>"
                     f"<tr><th>入市</th><th>方向</th><th>入</th><th>出</th><th>原因</th><th>淨點數</th><th>張</th></tr>{rows}</table></div>")
        else:
            stat = "<div class='fy-note'>還沒有完成的交易。</div>"
        cards.append(f"<div class='fy-card {cfg['css']}'><h2>{cfg['zh']}</h2><div class='fy-sub'>{esc(cfg['desc'])}</div>"
                     f"{status}{detail}{stat}</div>")
    asof = f"最新處理到 {esc(_paper_hhmm(st['last_bar']))}" if st.get("last_bar") else "還沒處理過 K 線"
    return (head + gate_box + f"<div class='fy-grid'>{''.join(cards)}</div>"
            f"<div class='fy-legend'>{asof}・逐筆紀錄 JSON：?view=futu_range&amp;report=paper</div>")


def build_futu_range_page(data):
    rows, s, symbol = data["rows"], data["summary"], data["symbol"]
    m = futu_market(symbol)                                           # [R127] 市場設定（恒指／ES）
    five = data.get("latest_5m") or {}
    intraday = m["intraday"] or bool(five)                            # [R130] ES 有 5 分 K 快照就當日內市場
    nav = (f"<div class='nav'><div class='brand'><div class='brand-logo'>{BRAND_LOGO_SVG}</div>"
           f"<h1 class='page-title'>{m['title']}</h1></div>"
           f"{page_nav(m['view'], extra=[('?view=dashboard', '📡 回 Futu 行情')] if m['intraday'] else [])}</div>")
    if not rows:
        hint = (f"本地執行 push_to_gcp.py 的 <span class='mono'>--backfill {esc(symbol)}</span> 補歷史，之後每 5 分鐘會自動更新。" if m["intraday"]
                else esc(m.get("empty_hint") or "GitHub Actions 的 es_daily_push.yml 每個交易日收市後推入 yfinance 的 ES 連續合約日線；第一次要手動 dispatch 補歷史。"))
        body = nav + f"<div class='section'>還沒有交易日 K 數據。{hint}</div>"
        return html_page(m["title"], body, head_extra=FY_CSS + fy_theme_css(m["view"]))
    latest = rows[-1]
    age = data.get("latest_5m_age_sec")
    stale = age is None or age > FUTU_STALE_SEC
    peak = data.get("peak") or {}
    periods = peak.get("periods") or {}
    trading = data["partial"] and not stale
    if intraday:
        state = "🟢 交易中" if trading else ("⚠️ 推送可能已停止" if data["partial"] else "🌙 休市／未開市")
        tk = str(five.get("time_key") or "")                              # [R135] 日期時間 ＋ 多久前
        upd = (f"⏱️ {esc(_day_label(tk[:10]))} {esc(tk[11:16])} 更新（{esc(countdown_text(age))} 前）" if age is not None and len(tk) >= 16
               else f"⏱️ {esc(countdown_text(age)) + ' 前更新' if age is not None else '—'}")
    else:                                                             # [R127] 只有日線：顯示最新收市日
        state = "📅 每日收市後更新（沒有日內 5 分 K）"
        upd = f"🗂️ 最新收市日 {esc(latest['date'])}"
    hero = (f"<div class='fy-hero'><span>💹 {'現價' if intraday else '最新收市'} <b>{_n(five.get('close') or peak.get('price') or latest['close'])}</b></span>"
            f"<span>📄 合約 {esc(data.get('contract') or (latest['source'].partition(':')[2] if latest.get('source') else '—'))}</span>"
            f"<span>{upd}</span>"
            f"<span>{state}</span></div>"
            f"<div class='fy-legend'>🅰️ 耗盡回落｜🅱️ 機率法｜🅲 時間點　✅ 已通知／已達成　⏳ 未到　❌ 通知後又破　{m['hours_zh']}</div>")
    daily_mt5 = str(latest.get("source") or "").startswith("mt5_cfd")
    five_mt5 = str(data.get("snap_source") or "").startswith("mt5_cfd")
    if m["key"] == "US" and (daily_mt5 or five_mt5):                 # [R229][R230] MT5 差價合約同 CME 對唔上
        what = ("日線同 5 分 K" if daily_mt5 and five_mt5 else "日線" if daily_mt5 else
                "日內 5 分 K（現價、已走、高低位通知、紙上交易）；日線已改用 yfinance CME 連續合約")
        hero += ("<div class='fy-warn'>⚠️ <b>" + what + " 數據源係 MT5 差價合約，有停頓同偏差，只供參考。</b>"
                 "2026-10-16 對富途 App 嘅 CME 期貨：ES 真實低 7,676／收 7,703，MT5 7,740／7,743；"
                 "NQ 真實高 30,225／低 29,269／收 29,391，MT5 30,535／29,878／29,930。"
                 "轉用 IB 延遲報價後呢行會自動消失。</div>")
    fc = data.get("forecast")
    day_fc = fc if fc else None
    day_date = ((periods.get("day") or {}).get("first")
                or (fc.get("date") if fc and fc.get("date") not in (None, "next") else data.get("next_day")))
    period_day = peak.get("today") or day_date                     # [R105] 本週／本月以目前交易日所在的那段為準
    today_label = m["session_zh"] if fc and fc.get("date") not in (None, "next") else "下一個交易日（開市前預測）"
    waiting = (f"⏳ {m['open_zh']}開始判斷高低位是否已出現。" if intraday else
               f"ℹ️ {m['short']} 暫時只有日線，沒有日內「已走」與高低位訊號；預測、預計範圍與過去紀錄照常。") if "day" not in periods else None
    accs = data.get("accuracy") or {}
    cards = ("<div class='fy-grid'>"
             + _fy_period_card("day", periods.get("day"), day_fc, data.get("signals") or {}, today_label, waiting,
                               accs.get("day"), day_date, symbol)
             + _fy_period_card("week", periods.get("week"), (periods.get("week") or {}).get("forecast"),
                               data.get("signals") or {}, "本週未開始", acc=accs.get("week"), day=period_day, symbol=symbol)
             + _fy_period_card("month", periods.get("month"), (periods.get("month") or {}).get("forecast"),
                               data.get("signals") or {}, "本月未開始", acc=accs.get("month"), day=period_day, symbol=symbol)
             + "</div>")
    review_html = "".join(f"<div class='log-card'><div class='log-ctx' style='white-space:pre-wrap;'>{esc(e.get('text', ''))}</div></div>"
                          for e in data.get("reviews") or [])
    reviews = (f"<details class='fy-more' open><summary>🧾 {esc(latest['date'])} 的檢討（{m['reviews_zh']}）</summary>{review_html}</details>"
               if review_html else "")
    bt, lt = data.get("backtest") or {}, data.get("live_track") or {}
    live = (f"實時紀錄 {lt['days']} 天：平均差 {_n(lt.get('mae'))} 點、落在預計範圍 {lt.get('coverage_80')}%" if lt.get("days")
            else "實時紀錄：從開始運作起每天累積")
    pct = lambda v: "—" if v is None else f"{v:.2f}%"
    stats = f"""
    <div class='grid'>
      <div class='card'><div class='card-title'>🎯 預測準確度（回測 {bt.get('days') or 0} 天）</div><div class='card-value'>±{_n(bt.get('mae'))}</div>
        <div class='card-desc'>預測與實際平均差（點）・落在預計範圍 {bt.get('coverage_80') if bt.get('coverage_80') is not None else '—'}%<br>{esc(live)}</div></div>
      <div class='card'><div class='card-title'>📊 一年平均波幅</div><div class='card-value'>{_n(s['avg_range'])}</div>
        <div class='card-desc'>中位數 {_n(s['median_range'])}・平均 {pct(s['avg_range_pct'])}</div></div>
      <div class='card'><div class='card-title'>📉 近 20 日平均波幅</div><div class='card-value'>{_n(s['avg_range_20'])}</div>
        <div class='card-desc'>ATR(14) {_n(s['atr_14'])}</div></div>
      <div class='card'><div class='card-title'>📌 {esc(s['last_date'] or '—')} 波幅位置</div><div class='card-value'>{'—' if s['last_range_percentile'] is None else str(s['last_range_percentile']) + '%'}</div>
        <div class='card-desc'>一年中 ≤ 這個波幅的日子佔比</div></div>
      <div class='card'><div class='card-title'>🗂️ 最新交易日 {esc(latest['date'])}{'（交易中）' if data['partial'] else '（已完結）'}</div>
        <div class='card-small'>開 {_n(latest['open'])}　高 {_n(latest['high'])}<br>低 {_n(latest['low'])}　收 {_n(latest['close'])}</div>
        <div class='card-desc'>波幅 {_n(latest['range'])}（{pct(latest['range_pct'])}）</div></div>
      <div class='card'><div class='card-title'>🏔️ 一年最大／最小波幅</div>
        <div class='card-small'>{_n((s['max_range'] or {}).get('range'))}（{esc((s['max_range'] or {}).get('date', '—'))}）<br>{_n((s['min_range'] or {}).get('range'))}（{esc((s['min_range'] or {}).get('date', '—'))}）</div>
        <div class='card-desc'>一年高 {_n(s['year_high'])}・低 {_n(s['year_low'])}</div></div>
    </div>"""
    table_rows = "".join(
        f"<tr><td>{esc(r['date'])}</td><td>{_n(r['open'])}</td><td>{_n(r['high'])}</td>"
        f"<td>{_n(r['low'])}</td><td>{_n(r['close'])}</td>"
        f"<td class='{pnl_class(r['change'])}'>{fmt_num(r['change'], '{:+,.0f}')}</td>"
        f"<td><b>{_n(r['range'])}</b></td><td>{pct(r['range_pct'])}</td>"
        f"<td>{_n(r.get('forecast'))}</td>"
        f"<td class='muted'>{(_n(r.get('forecast_lo')) + '–' + _n(r.get('forecast_hi'))) if r.get('forecast') else '—'}</td>"
        f"<td class='{'' if not r.get('forecast') else ('pos' if r['forecast_lo'] <= r['range'] <= r['forecast_hi'] else 'neg')}'>"
        f"{'—' if not r.get('forecast') else ('✅' if r['forecast_lo'] <= r['range'] <= r['forecast_hi'] else '❌')} "
        f"{fmt_num((r['range'] - r['forecast']) if r.get('forecast') else None, '{:+,.0f}')}</td>"
        f"<td class='muted'>{esc(r['source'].partition(':')[2] or r['source'])}</td></tr>"
        for r in reversed(rows))
    extras = (_fy_paper(data) + _fy_money(data, symbol)) if intraday else (                    # [R127][R130][R134] ES 沒有 5 分 K
        "<div class='section-header'>📒 紙上交易／💰 四個方向</div>"
        f"<div class='fy-legend'>{m['short']} 暫時只有每日收市後的日線，紙上交易與高低位訊號要等有 5 分 K 推送才開（本地執行 futu/mt5_push.py）；"
        "研究結果見 research/us_futures/（ES 8 年、NQ 4 年：蛇蟠陣無效，波幅預測與高低位訊號比恒指準）。</div>")
    body = nav + print_toolbar_html(m['title']) + hero + cards + reviews + extras + f"""
    <div class='section-header'>📊 過去一年</div>
    {stats}
    <div class='section'><h2>📉 高低收走勢（日線／週線／月線）</h2>
      {futu_price_chart(rows, data)}
    </div>
    <div class='section'><h2>📈 每日波幅與預測（{esc(s['first_date'] or '—')} 至 {esc(latest['date'])}，{len(rows)} 個交易日）</h2>
      {futu_range_chart(rows)}
    </div>
    <details class='fy-more'><summary>📋 每日 OHLC 與波幅明細</summary>
      <div class='scroll' style='max-height:520px; margin-top:10px;'><table>
        <tr><th>交易日</th><th>開</th><th>高</th><th>低</th><th>收</th><th>漲跌</th><th>波幅</th><th>波幅%</th><th>HAR 預測</th><th>預計範圍（八成）</th><th>實際−預測</th><th>合約</th></tr>
        {table_rows}</table></div>
    </details>
    <details class='fy-more'><summary>ℹ️ 怎樣算的</summary>
      <div class='fy-note' style='font-size:13px;'>
        <p>📅 <b>交易日</b> = {m['day_zh']}。
        即月期貨在最後交易日當天轉下月，不做價差調整。</p>
        <p>🔮 <b>波幅預測（HAR）</b>：用前 1 天、前 5 天、前 22 天的波幅預測今天，每天只用之前的數據重新計算；預計範圍（十次有八次落在這裡，即統計上的 80% 區間）來自過去的預測誤差。
        高位 ≈ 昨收 + 0.43 × 預測波幅，低位 ≈ 昨收 − 0.39 × 預測波幅。週、月 = 第一天預測 × √交易日數（已按過去數據校準）。</p>
        <p>🅰️ <b>耗盡回落</b>：已走 ≥ 80% 預期波幅，而且離高（低）位 ≥ 50% 預期波幅。
        🅱️ <b>機率法</b>：按剩餘時間估「之後再創新高（低）」的機率，低於 5% 就通知；回測中機率與實際命中一致。
        🅲 <b>時間點</b>：今日 16:30、本週第 4 個、本月第 15 個交易日收市時，離高（低）位 ≥ 40% 預期波幅。
        任一訊號第一次出現就發 Telegram（每 15 分鐘送一次）。</p>
        <p>⚠️ 統計估計，不是交易建議；只顯示，不影響下單。3 年回測見 research/hsi_futures_range/BACKTEST_REPORT.md。
        原始數據：<a href='?view=futu_range&amp;format=json&amp;symbol={esc(symbol)}'>JSON</a></p>
      </div>
    </details>"""
    return html_page(f"風揚陣・即月期貨波幅 {symbol}", body, head_extra=FY_CSS + fy_theme_css(m["view"]) + PRINT_CSS)


def handle_futu_api_get(symbol=None):
    snap = read_futu_snapshot(_futu_text(symbol, 32).upper() or None)
    if snap.get("error"):
        return _json_response({"status": "error", "message": "storage read failed"}, 503)
    if not snap:
        return _json_response({"status": "empty", "message": "尚未收到 Futu 行情"}, 200)
    age = futu_age_sec(snap)
    return _json_response({"status": "ok", "age_sec": None if age is None else int(age),
                           "stale": age is None or age > FUTU_STALE_SEC, **snap}, 200)


# =============================================================================
# 📡 POST handlers
# =============================================================================
def parse_payload(req):
    try:
        raw = req.get_data().decode("utf-8")
    except UnicodeDecodeError:
        return None
    clean = raw.replace("\x00", "").strip()          # MT5 char arrays often end with \0  [R60]
    if not clean:
        return {}
    try:
        data = json.loads(clean)
    except ValueError:
        data = req.get_json(force=True, silent=True)
    return data if isinstance(data, dict) else {}


# =============================================================================
# 🌐 Web pages (read-only except the explicit dashboard actions)
# =============================================================================
BASE_CSS = """
:root { --primary:#0f62fe; --success:#198754; --danger:#dc3545; --warning:#d97706; --bg:#f4f7fb; --card:#fff; --text:#161616; --muted:#6c757d; color-scheme: light; }
* { box-sizing:border-box; }
body { font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; background:var(--bg); color:var(--text); padding:20px 15px; margin:0; }
/* [R257] 使用者 11-07：投資人 70 歲以上，字同圖要大 → 全頁放大 1.3 倍（列印唔放大） */
@media screen { body { zoom:1.3; } }
.container { max-width:1050px; margin:0 auto; }
.nav { display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:24px; padding:15px 20px; background:var(--card); border-radius:12px; box-shadow:0 2px 10px rgba(0,0,0,.03); }
.nav a { color:var(--primary); text-decoration:none; font-weight:bold; font-size:14px; margin-left:15px; }
.nav-links { display:flex; flex-wrap:wrap; gap:8px; align-items:center; }
.nav-link { display:inline-block; padding:7px 12px; border-radius:20px; font-size:13px; font-weight:700;
            text-decoration:none; color:var(--primary); background:#eef4ff; white-space:nowrap; }
.nav-link:hover { background:#dbe7ff; }
.nav-grouped { flex-direction:column; align-items:stretch; gap:6px; }
.nav-row { display:flex; flex-wrap:wrap; gap:6px 8px; align-items:center; }
.nav-group { font-size:13px; font-weight:700; color:var(--muted); min-width:58px; letter-spacing:1px; }
.nav-row a.nav-link { margin-left:0; }
.hub .nav-grouped { width:fit-content; max-width:100%; margin:0 auto 22px; }
.nav-current { background:#0f62fe; color:#fff; cursor:default; }
.brand { display:flex; align-items:center; gap:10px; min-width:0; }
.brand-logo { width:34px; height:34px; flex-shrink:0; }
.brand-logo svg { width:100%; height:100%; display:block; }
.page-title { font-size:18px; font-weight:bold; margin:0; }
.grid { display:grid; gap:16px; margin-bottom:24px; grid-template-columns:repeat(auto-fit,minmax(190px,1fr)); }
.card { background:var(--card); padding:20px; border-radius:16px; box-shadow:0 4px 15px rgba(0,0,0,.04); }
.card-title { font-size:13px; color:var(--muted); margin-bottom:8px; font-weight:600; }
.card-value { font-size:24px; font-weight:bold; }
.card-small { font-size:16px; font-weight:bold; }
.card-desc { font-size:12px; color:#adb5bd; margin-top:8px; }
.section { background:var(--card); padding:25px; border-radius:16px; box-shadow:0 4px 15px rgba(0,0,0,.04); margin-bottom:24px; }
.section-header { font-size:16px; font-weight:700; margin:30px 0 15px; padding-bottom:10px; border-bottom:2px solid #e9ecef; }
h2 { font-size:17px; margin:0 0 16px; }
.pos { color:var(--success)!important; } .neg { color:var(--danger)!important; } .muted { color:var(--muted)!important; }
table { width:100%; border-collapse:collapse; font-size:13px; }
th, td { padding:10px 12px; text-align:left; border-bottom:1px solid #f1f3f5; }
th { color:var(--muted); font-weight:600; background:#f8f9fa; position:sticky; top:0; }
.scroll { max-height:350px; overflow:auto; }
.mono { font-family:"Courier New",Courier,monospace; white-space:pre-wrap; }
.log-box { background:#f8f9fa; border-left:4px solid var(--primary); padding:12px 16px; border-radius:0 8px 8px 0; max-height:300px; overflow-y:auto; }
.log-line { margin-bottom:6px; font-size:13px; border-bottom:1px dashed #e9ecef; padding-bottom:4px; }
.log-card { background:#f8f9fa; border-left:4px solid var(--primary); padding:14px 18px; margin-bottom:12px; border-radius:0 8px 8px 0; }
.log-ctx { color:#495057; line-height:1.6; font-size:13px; margin-bottom:8px; word-break:break-word; }
.log-res { font-weight:bold; font-size:14px; padding-top:8px; border-top:1px dashed #dee2e6; }
.badge { padding:4px 8px; border-radius:4px; font-weight:bold; font-size:11px; }
.badge-high { background:#f8d7da; color:#721c24; } .badge-medium { background:#fff3cd; color:#856404; }
.badge-imminent { background:var(--danger); color:#fff; animation:blink 1.5s infinite; }
@keyframes blink { 50% { opacity:.5; } }
.btn { display:inline-block; padding:14px 24px; border-radius:8px; margin:6px; font-weight:bold; color:#fff; text-decoration:none; }
.btn-open { background:var(--success); } .btn-lock { background:var(--danger); } .btn-primary { background:var(--primary); } .btn-dark { background:#212529; }
.banner { padding:12px; margin-bottom:20px; border-radius:8px; font-weight:bold; }
.level-box { background:#f8f9fa; padding:16px; border-radius:8px; }
"""


BAZHENTU_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bazhentu.html")
BAZHENTU_LEVELS_URL = os.environ.get(
    "BAZHENTU_LEVELS_URL",
    "https://raw.githubusercontent.com/ai93560137/20260918/claude/gifted-carson-v2tvhw/tradingview/data_external/levels.json")
BAZHENTU_LEVELS_GCS = "bazhentu/levels.json"                              # GitHub 抓不到時的後備
BAZHENTU_CACHE_SEC = 120
_bazhentu_cache = {"ts": 0.0, "data": None}


FACTSHEET_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "factsheet.html")   # [R132]


def serve_factsheet():
    return _serve_static_html(FACTSHEET_FILE, "八陣圖策略書")


def serve_bazhentu():
    return _serve_static_html(BAZHENTU_FILE, "八陣圖指令台")


def handle_bazhentu_api_get():
    """指令台的通道數據：GitHub raw → 記憶體快取 → GCS 後備。只讀，不碰電閘與下單。"""
    now = now_ts()
    cached = _bazhentu_cache["data"]
    if cached is not None and now - _bazhentu_cache["ts"] < BAZHENTU_CACHE_SEC:
        return _json_response(cached, 200)
    data = None
    try:
        response = requests.get(BAZHENTU_LEVELS_URL, timeout=8, headers={"Cache-Control": "no-cache"})
        if response.ok:
            body = response.json()
            if isinstance(body, dict) and isinstance(body.get("hsi"), dict):
                body.pop("log", None)                                     # 抓取日誌不用給瀏覽器
                body["served_from"] = "github"
                data = body
                try:
                    gcs_write_text(BAZHENTU_LEVELS_GCS, json.dumps(body, ensure_ascii=False))
                except Exception as exc:                                  # 後備寫不進去不影響回應
                    print(f"⚠️ [八陣圖 levels 後備寫入失敗] {exc}", flush=True)
    except Exception as exc:
        print(f"⚠️ [八陣圖 levels 抓取失敗] {exc}", flush=True)
    if data is None:
        fallback = gcs_read_json(BAZHENTU_LEVELS_GCS, None)
        if isinstance(fallback, dict):
            fallback["served_from"] = "gcs 後備（GitHub 暫時抓不到）"
            data = fallback
    if data is None:
        return _json_response({"status": "error", "message": "levels.json 抓不到，也沒有後備副本"}, 503)
    _bazhentu_cache.update(ts=now, data=data)
    return _json_response(data, 200)

# [R253] 舊 XAUUSD（電閘／錦囊／送單）已由天覆陣獨立服務 zhuge-xau 取代（使用者 10-20），本服務只留富途／恒指／各陣頁面。
XAU_URL = os.environ.get("XAU_URL", "https://zhuge-xau-1056099871997.europe-west1.run.app/")
XAU_REMOVED_VIEWS = ("gates", "gates_app", "order", "order_app", "jinnang", "jinnang_sheet", "jinnang_tracker",
                     "info", "reset", "dashboard")


def xau_moved_page():
    body = (f"<div class='nav'><h1 class='page-title'>🌌 XAUUSD 已搬去天覆陣</h1>{page_nav('')}</div>"
            f"<div class='section'><p>舊嘅投資人日誌、關卡開關、送單參數、錦囊兩頁同控制台已經停用（R253）。"
            f"黃金而家由天覆陣獨立服務負責：<a href='{esc(XAU_URL)}'>{esc(XAU_URL)}</a></p></div>")
    return html_page("XAUUSD 已搬去天覆陣", body), 410


PAGE_LINKS = [
    ("welcome", "🏠 首頁"),
    ("futu_range", "🌬️ 風揚陣恆指波幅"),                       # [R105] 每頁頂都能到風揚陣
    ("es_range", "🇺🇸 風揚陣ES 波幅"),                            # [R127] ES 標普 500 期貨
    ("nq_range", "🇺🇸 風揚陣NQ 波幅"),                            # [R158] NQ 納指 100 期貨
    ("bazhentu", "🐍 蛇蟠陣"),                       # [R131] 改為本服務託管
    ("dizai", "⛰️ 地載陣"),                                 # [R137] 1 分 K RSI 逆市前向測試（公開）
    ("yunchui", "☁️ 雲垂陣"),                               # [R159] 賣跨式＋期貨 Δ 對沖（公開）
    ("canary", "🐤 金絲雀"),                                # [R160] 市場風險天氣預報（只顯示）
    ("htf", "📈 鳥翔 HTF 掛單"),                                  # [R165] 港台日美高漲旗型每日掛單（鳥翔分支）
    ("longfei", "🐉 龍飛陣"),                                   # [R201] AI 自動交易恒指大期（成績、持倉、決策）
    ("huyi", "🐯 虎翼"),                                        # [R357] 大跌股賣期權（使用者 10-30 開陣）
    ("analyst", "📝 龍飛陣分析"),                                # [R329] 每日分析欄，全部日子累積（使用者 10-26）
    ("charts", "📐 斐波那契回撤分析圖"),                                     # [R258] 各陣分析圖（龍飛陣斐波那契等）
    ("qimen", "🔮 奇門遁甲"),                                   # [R368] 占卦記錄簿（全部紙上；知識庫 ?view=qimen_kb）
    ("rules", "📏 人手交易守則"),                               # [R284] 使用者 10-22：人手落單前睇（龍飛陣由成交分析整理）
    ("strategies", "🧭 策略總表"),
    ("fund_report", "📊 基金報告"),                         # [R152] 富途已實現盈虧（月／季／年）                          # [R144] 全部策略與現時持倉方向
    (XAU_URL, "🌌 天覆陣 XAUUSD"),                               # [R253] 舊 XAUUSD 頁面移去天覆陣 zhuge-xau
]


# [R256] 導覽列分類（使用者 11-07「網頁比較亂」）；PAGE_LINKS 未列入任何一類嘅會放「其他」。
PAGE_GROUPS = [
    ("總覽", ["welcome", "strategies", "fund_report", "canary", "rules"]),
    ("恒指", ["yunchui", "futu_range", "bazhentu", "dizai", "longfei", "analyst"]),
    ("美股期貨", ["es_range", "nq_range"]),
    ("股票", ["huyi", "htf"]),
    ("黃金・圖表", [XAU_URL, "charts"]),
]


def page_nav(current, extra=()):
    def one(view, label):
        # [R91] 完整網址 = 站外的頁，直接連出去並另開分頁；其餘照舊用 ?view=。
        if view.startswith("http"):
            return (f"<a class='nav-link' href='{esc(view)}' target='_blank' "
                    f"rel='noopener noreferrer'>{label} ↗</a>")
        if view == "analyst" and _analyst_new_results():       # [R360] 有新計分結果：導覽列提示
            label += " 🔴"
        if view == current:
            return f"<span class='nav-link nav-current'>{label}</span>"
        return f"<a class='nav-link' href='?view={view}'>{label}</a>"

    # [R256] 使用者 11-07「網頁比較亂」：導覽列按類別分行（總覽／恒指／美股期貨／股票／黃金），每行前面有細標籤。
    labels = dict(PAGE_LINKS)
    used = set()
    rows = []
    for title, views in PAGE_GROUPS:
        cells = "".join(one(v, labels[v]) for v in views if v in labels)
        used.update(views)
        if cells:
            rows.append(f"<div class='nav-row'><span class='nav-group'>{esc(title)}</span>{cells}</div>")
    rest = "".join(one(v, l) for v, l in PAGE_LINKS if v not in used)
    rest += "".join(f"<a class='nav-link' href='{href}'>{esc(label)}</a>" for href, label in extra)
    if rest:
        rows.append(f"<div class='nav-row'><span class='nav-group'>其他</span>{rest}</div>")
    return f"<nav class='nav-links nav-grouped' aria-label='頁面導覽'>{''.join(rows)}</nav>"


# [R355] 使用者 10-29「分頁加 logo，容易找」→「扇形圖案」：瀏覽器分頁圖示（內嵌 SVG，深藍圓角底＋金色羽扇）
FAVICON_LINK = ("<link rel='icon' type='image/svg+xml' href=\"data:image/svg+xml,"
                "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='14' fill='%230b2a5b'/%3E%3Cpath d='M32 44C14 38 9 22 16 12C22 5 42 5 48 12C55 22 50 38 32 44Z' fill='%23f2c94c'/%3E%3Cpath d='M32 44L20 12M32 44L26 8M32 44V7M32 44L38 8M32 44L44 12'"
                " stroke='%230b2a5b' stroke-width='1.6' stroke-linecap='round'/%3E%3Crect x='30' y='42' width='4' height='17' rx='2' fill='%23c8962e'/%3E%3Ccircle cx='32' cy='44' r='3' fill='%23c8962e'/%3E%3C/svg%3E\">")


# [R388] 使用者 11-18「唔好俾人知我地用 AI 或者 Claude，免攻擊」：公開網頁輸出前，將講我哋用 AI／Claude 嘅字眼換走。
# 只換指我哋系統嘅固定說法（市場評論入面講 AI 行業嘅字眼照留）；JSON 原始數據唔改。
PUBLIC_SCRUB = (
    ("模擬唔叫 AI（R295，改即日回測）", "改即日回測"),
    ("10-26 起模擬倉唔再叫 AI（R295），下面 🧪 模擬倉係之前 AI 模擬嘅成績。", "下面 🧪 模擬倉係 10-26 前嘅模擬成績。"),
    ("（AI，10-26 前）", "（10-26 前）"),
    ("龍飛陣嘅 AI 交易", "龍飛陣嘅程式交易"),
    ("AI 程式自動落單", "程式自動落單"), ("AI 自動：", "程式自動："), ("AI 真倉", "程式真倉"),
    ("AI 自動交易", "程式自動交易"), ("AI 自主", "程式自主"), ("AI 揀", "程式揀"), ("叫 AI", "叫程式"), ("幫到 AI", "幫到程式"),
    ("AI 模擬", "程式模擬"), ("AI 單", "程式單"), ("AI 照", "程式照"), ("（AI ", "（程式 "),
    ("；AI ", "；龍飛 "), (">AI：", ">判斷："), ("AI：", "判斷："),
    ("Claude 每根", "每根"), ("Claude", "程式"), ("API call", "外部呼叫"), ("唔使 API", "唔使外部"),
)


def public_scrub(text):
    for a, b in PUBLIC_SCRUB:
        text = text.replace(a, b)
    return text


# [R390] 使用者 11-19（經分析欄轉）「網頁唔好用『使用者』字眼」，稱呼改「龍飛」：分析欄三頁整頁輸出前換字（數據每日重寫都會帶返）
NO_USER_WORD_PAGES = {"龍飛陣分析", "龍飛分析原文", "每日九篇"}


def html_page(title, body, head_extra=""):
    if title in NO_USER_WORD_PAGES:
        out = html_page_raw(title, body, head_extra)
        return out.replace("使用者", "龍飛")
    return html_page_raw(title, body, head_extra)


def html_page_raw(title, body, head_extra=""):
    title, body = public_scrub(title), public_scrub(body)
    return (f"<!DOCTYPE html><html><head><meta charset='utf-8'>"
            f"<meta name='viewport' content='width=device-width, initial-scale=1.0'>"
            f"<meta name='color-scheme' content='light only'>"
            f"<title>{esc(title)}</title>{FAVICON_LINK}<style>{BASE_CSS}</style>{head_extra}</head>"
            f"<body><div class='container'>{body}</div></body></html>")


# [R157] 投資人列印：「列印成 PDF」按鈕（瀏覽器列印視窗揀「另存為 PDF」）＋列印版面。
# 區塊、卡片、表格列、圖都唔喺中間斷開，放唔落就去下一頁；導覽列同按鈕列印時隱藏。
PRINT_CSS = """<style>
.print-bar { display:flex; flex-wrap:wrap; gap:10px; align-items:center; margin:-10px 0 16px; }
.print-btn { background:#0f62fe; color:#fff; border:0; border-radius:20px; padding:9px 18px; font-size:14px; font-weight:700; cursor:pointer; }
.print-btn:hover { background:#0b4fd1; }
.print-hint { font-size:12px; color:var(--muted); }
.print-only { display:none; }
@page { size:A4; margin:12mm; }
@media print {
  html, body { background:#fff !important; padding:0 !important; }
  body { -webkit-print-color-adjust:exact; print-color-adjust:exact; font-size:12px; }
  .container { max-width:none !important; width:100% !important; }
  .nav, .nav-links, .print-bar, .no-print { display:none !important; }
  .print-only { display:block !important; margin:0 0 8px; font-size:11px; color:#555; }
  .section, .fy-card, .fy-hero, .fy-howto, .fy-hist, details.fy-more, .card, .grid > *, .fy-grid > *,
  table, tr, svg, img, figure, h2, h3, li, .fy-row, .fy-sig { break-inside:avoid; page-break-inside:avoid; }
  h1, h2, h3, summary { break-after:avoid; page-break-after:avoid; }
  .section, .fy-card, .fy-howto, details.fy-more, .card { box-shadow:none !important; border:1px solid #d0d5dd; }
  .scroll { overflow:visible !important; max-height:none !important; }
  table { width:100% !important; }
  td, th { white-space:normal !important; }
  svg { max-width:100%; height:auto; }
  a { color:inherit; text-decoration:none; }
  .print-keep { break-inside:avoid; page-break-inside:avoid; }
  thead { display:table-header-group; }   /* 表頭每頁重印 */   /* 一個陣嘅標題＋表格作一塊，標題唔孤立 */
  .print-flow { break-inside:auto !important; page-break-inside:auto !important; }   /* 好長嘅區塊（例：策略總表）：區塊內可跨頁，但表格列、小標題仍然唔斷 */
}
</style>"""


def print_toolbar_html(title):
    """按鈕＋列印時先出嘅標題行（列印時間用香港時間）。"""
    return (f"<div class='print-bar'><button class='print-btn' type='button' onclick='window.print()'>🖨️ 列印成 PDF</button>"
            "<span class='print-hint'>撳完喺列印視窗「目的地」揀「另存為 PDF」；內容放唔落一頁就會自動去下一頁，唔會斷開。</span></div>"
            f"<div class='print-only'>{esc(title)}　列印時間（香港）：<span id='print-time'></span></div>"
            "<script>(function(){function t(){var e=document.getElementById('print-time');if(e)e.textContent="
            "new Date().toLocaleString('zh-HK',{timeZone:'Asia/Hong_Kong',hour12:false})+' HKT';window.__printing=true}"
            "window.addEventListener('beforeprint',t);window.addEventListener('afterprint',function(){window.__printing=false});})();</script>")


def pnl_class(value):
    number = to_float(value)
    if number is None or number == 0:
        return "muted"
    return "pos" if number > 0 else "neg"


# =============================================================================
# 🪶 品牌 Logo（彩色）：羽扇（諸葛亮）＋ 上升走勢，藍→綠漸層徽章
#   - 純內嵌 SVG，不依賴字型或外部圖檔；同一頁只出現一次，漸層 id 不會相撞
# =============================================================================
BRAND_LOGO_SVG = """
<svg viewBox='0 0 64 64' role='img' aria-label='智能諸葛亮' focusable='false'>
  <defs>
    <linearGradient id='zgBadge' x1='0' y1='0' x2='1' y2='1'>
      <stop offset='0%' stop-color='#6aa9ff'/><stop offset='46%' stop-color='#0f62fe'/>
      <stop offset='100%' stop-color='#0aa06e'/>
    </linearGradient>
    <linearGradient id='zgVisor' x1='0' y1='0' x2='0' y2='1'>
      <stop offset='0%' stop-color='#17356f'/><stop offset='100%' stop-color='#0b1f45'/>
    </linearGradient>
    <linearGradient id='zgSpark' x1='0' y1='1' x2='1' y2='0'>
      <stop offset='0%' stop-color='#ffd166'/><stop offset='100%' stop-color='#ff8c1a'/>
    </linearGradient>
  </defs>
  <rect x='2' y='2' width='60' height='60' rx='18' fill='url(#zgBadge)'/>
  <rect x='2' y='2' width='60' height='60' rx='18' fill='none' stroke='#ffffff' stroke-opacity='.22' stroke-width='1.5'/>
  <path d='M32 16.5v-4' stroke='#ffffff' stroke-width='2.6' stroke-linecap='round'/>
  <circle cx='32' cy='9.5' r='4.6' fill='#ffffff' fill-opacity='.28'/>
  <circle cx='32' cy='9.5' r='3' fill='url(#zgSpark)'/>
  <path d='M22 48h20a7 7 0 0 1 7 7v3H15v-3a7 7 0 0 1 7-7z' fill='#ffffff' fill-opacity='.72'/>
  <rect x='8.5' y='26' width='5.5' height='11' rx='2.75' fill='#ffffff' fill-opacity='.8'/>
  <rect x='50' y='26' width='5.5' height='11' rx='2.75' fill='#ffffff' fill-opacity='.8'/>
  <rect x='13' y='16' width='38' height='33' rx='13' fill='#ffffff'/>
  <rect x='18.5' y='21.5' width='27' height='18' rx='9' fill='url(#zgVisor)'/>
  <circle cx='26.5' cy='28.8' r='3.5' fill='#8fe3ff'/><circle cx='25.4' cy='27.6' r='1.25' fill='#ffffff'/>
  <circle cx='37.5' cy='28.8' r='3.5' fill='#8fe3ff'/><circle cx='36.4' cy='27.6' r='1.25' fill='#ffffff'/>
  <path d='M27.6 34.4q4.4 3.4 8.8 0' fill='none' stroke='#8fe3ff' stroke-width='2.1' stroke-linecap='round'/>
  <circle cx='16.6' cy='34.5' r='2.1' fill='#ff8c1a' fill-opacity='.5'/>
  <circle cx='47.4' cy='34.5' r='2.1' fill='#ff8c1a' fill-opacity='.5'/>
  <circle cx='24.6' cy='55' r='1.9' fill='#0aa06e' fill-opacity='.75'/>
  <path d='M29.6 55h12' stroke='#0f62fe' stroke-opacity='.32' stroke-width='2.4' stroke-linecap='round'/>
</svg>
"""

WELCOME_CSS = """
<style>
.hub { max-width:840px; margin:36px auto 0; }
.hub-head { display:flex; align-items:center; justify-content:center; gap:16px; margin-bottom:30px; }
.hub-logo { width:76px; height:76px; flex-shrink:0; filter:drop-shadow(0 6px 14px rgba(15,98,254,.28)); }
.hub-logo svg { width:100%; height:100%; display:block; }
.hub-names { text-align:left; }
.hub-word { font-size:30px; font-weight:900; letter-spacing:3px; margin:0; color:#0f62fe; line-height:1.15; }
@supports ((background-clip:text) or (-webkit-background-clip:text)) {
  .hub-word { background:linear-gradient(95deg,#0f62fe 10%,#0aa06e 90%); -webkit-background-clip:text; background-clip:text; color:transparent; }
}
.hub-sub { font-size:12px; color:var(--muted); letter-spacing:2px; margin-top:4px; }
.hub .nav-links { justify-content:center; margin-bottom:22px; }
.tiles { display:grid; grid-template-columns:repeat(3,1fr); gap:18px; }
.tile { display:flex; flex-direction:column; align-items:center; justify-content:center; gap:12px;
        padding:26px 14px 22px; min-height:186px; background:var(--card); border-radius:24px;
        box-shadow:0 6px 18px rgba(0,0,0,.06); text-decoration:none; border:2px solid transparent;
        transition:transform .12s ease, box-shadow .12s ease; }
.tile svg { width:74px; height:74px; flex-shrink:0; }
.tile-text { text-align:center; }
.tile-label { font-size:16px; font-weight:800; color:var(--text); letter-spacing:.5px; }
.tile-sub { font-size:11px; color:var(--muted); margin-top:3px; letter-spacing:.5px; }
.tile:hover { transform:translateY(-3px); box-shadow:0 10px 24px rgba(0,0,0,.12); }
.tile:active { transform:scale(.97); }
.tile:focus-visible { outline:none; border-color:currentColor; box-shadow:0 0 0 4px rgba(15,98,254,.25); }
.hub-foot { text-align:center; font-size:11px; color:#c7ccd1; margin:32px 0 10px; letter-spacing:.5px; }
@media (max-width:640px) {
  .hub { margin-top:16px; }
  .hub-head { gap:12px; margin-bottom:20px; }
  .hub-logo { width:58px; height:58px; }
  .hub-word { font-size:23px; letter-spacing:2px; }
  .tiles { grid-template-columns:repeat(2,1fr); gap:13px; }
  .tile { min-height:150px; padding:18px 10px 16px; gap:9px; border-radius:20px; }
  .tile svg { width:58px; height:58px; }
  .tile-label { font-size:14px; }
  .tiles a:last-child:nth-child(odd) { grid-column:span 2; flex-direction:row; min-height:92px; gap:16px; }
  .tiles a:last-child:nth-child(odd) .tile-text { text-align:left; }
}
@media (prefers-reduced-motion:reduce) { .tile { transition:none; } .tile:hover, .tile:active { transform:none; } }
</style>
"""

SVG_OPEN = ("<svg viewBox='0 0 48 48' fill='none' stroke='currentColor' stroke-width='2.6' "
            "stroke-linecap='round' stroke-linejoin='round' aria-hidden='true' focusable='false'>")

HUB_ICONS = {
    # 投資人日誌：K 線走勢圖
    "info": SVG_OPEN + ("<path d='M7 6v36h34'/>"
                        "<rect x='13' y='21' width='9' height='14' rx='2.5'/><path d='M17.5 14v7M17.5 35v5'/>"
                        "<rect x='29' y='12' width='9' height='13' rx='2.5'/><path d='M33.5 7v5M33.5 25v6'/>"
                        "</svg>"),
    # 關卡開關（獨立版）：視窗裡的開關
    "gates_app": SVG_OPEN + ("<rect x='5' y='8' width='38' height='32' rx='5'/><path d='M5 17h38'/>"
                             "<path d='M10 12.5h.02M14 12.5h.02'/>"
                             "<rect x='11' y='21' width='16' height='8' rx='4'/><circle cx='23' cy='25' r='2.2'/>"
                             "<rect x='11' y='31.5' width='16' height='8' rx='4'/><circle cx='15' cy='35.5' r='2.2'/>"
                             "<path d='M31 25h6M31 35.5h6'/></svg>"),
    # 關卡開關（內建版）：雲端（函式內建）＋下方的開關
    "gates": SVG_OPEN + ("<path d='M15 27h17a8.5 8.5 0 0 0 1.4-16.9A11.5 11.5 0 0 0 11.6 11 7.5 7.5 0 0 0 13 27h2'/>"
                         "<rect x='13' y='32' width='22' height='11' rx='5.5'/>"
                         "<circle cx='29.5' cy='37.5' r='3'/></svg>"),
    # 送單參數：JSON 封包送出
    "order_app": SVG_OPEN + ("<path d='M11 7h20l7 7v27a2 2 0 0 1-2 2H11a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2z'/>"
                             "<path d='M30 7v8h8'/>"
                             "<path d='M19 23c-2 0-3 1-3 2.8v1.6c0 1.3-.9 1.8-1.8 1.8.9 0 1.8.5 1.8 1.8v1.6c0 1.8 1 2.8 3 2.8'/>"
                             "<path d='M28 23c2 0 3 1 3 2.8v1.6c0 1.3.9 1.8 1.8 1.8-.9 0-1.8.5-1.8 1.8v1.6c0 1.8-1 2.8-3 2.8'/>"
                             "</svg>"),
    # 錦囊執行單：夾板上的單據與打勾
    "jinnang_sheet": SVG_OPEN + ("<path d='M16 8H12a2 2 0 0 0-2 2v30a2 2 0 0 0 2 2h24a2 2 0 0 0 2-2V10a2 2 0 0 0-2-2h-4'/>"
                                 "<rect x='17' y='5' width='14' height='7' rx='2.2'/>"
                                 "<path d='M16 22h16M16 29h16'/>"
                                 "<path d='M16 35.5l2.6 2.6L23 33.5'/></svg>"),
    # 錦囊九十筆：九宮格，最後一格打勾
    "jinnang_tracker": SVG_OPEN + ("<rect x='7' y='7' width='10' height='10' rx='2.2'/>"
                                   "<rect x='19' y='7' width='10' height='10' rx='2.2'/>"
                                   "<rect x='31' y='7' width='10' height='10' rx='2.2'/>"
                                   "<rect x='7' y='19' width='10' height='10' rx='2.2'/>"
                                   "<rect x='19' y='19' width='10' height='10' rx='2.2'/>"
                                   "<rect x='31' y='19' width='10' height='10' rx='2.2'/>"
                                   "<rect x='7' y='31' width='10' height='10' rx='2.2'/>"
                                   "<rect x='19' y='31' width='10' height='10' rx='2.2'/>"
                                   "<rect x='31' y='31' width='10' height='10' rx='2.2'/>"
                                   "<path d='M33.4 36l2.1 2.1L39 34.6'/></svg>"),
    # 系統控制台：儀表板指針
    "dashboard": SVG_OPEN + ("<path d='M8 35a16 16 0 1 1 32 0'/><path d='M24 35l9-9'/><circle cx='24' cy='35' r='3'/>"
                             "<path d='M24 13v3M12.6 18.6l2.1 2.1M35.4 18.6l-2.1 2.1M8 35h3M37 35h3'/></svg>"),
}

# href, 圖示, 標籤, 副標, 圖示顏色
HUB_TILES = [
    ("?view=info", "info", "投資人日誌", "實盤績效與 GCP 決策", "#0f62fe"),
    ("?view=gates_app", "gates_app", "關卡開關", "逐關開關與逐關測試", "#d97706"),
    ("?view=order_app", "order_app", "送單參數", "webhook 封包欄位", "#0aa06e"),
    ("?view=jinnang_sheet", "jinnang_sheet", "錦囊執行單", "思考流程與單筆執行單", "#2c6b7a"),
    ("?view=jinnang_tracker", "jinnang_tracker", "錦囊九十筆", "人手下單的合規訓練", "#6d5bd0"),
    ("?view=dashboard", "dashboard", "系統控制台", "管理員・電閘與帳戶", "#212529"),
]


def render_welcome_page():
    # [R168] 使用者 2026-10-12：首頁六個大按鈕已不合用，只留品牌列＋導覽列（HUB_TILES／HUB_ICONS 保留，未用）
    tiles = "".join(
        f"<a class='tile' href='{href}' title='{esc(label)}（{esc(sub)}）' aria-label='{esc(label)}，{esc(sub)}'>"
        f"<span style='color:{color}; display:flex;'>{HUB_ICONS[icon]}</span>"
        f"<span class='tile-text'><div class='tile-label'>{esc(label)}</div>"
        f"<div class='tile-sub'>{esc(sub)}</div></span></a>"
        for href, icon, label, sub, color in HUB_TILES
    )
    body = f"""
    <div class='hub'>
      <div class='hub-head'>
        <div class='hub-logo'>{BRAND_LOGO_SVG}</div>
        <div class='hub-names'>
          <h1 class='hub-word'>智能諸葛亮</h1>
          <div class='hub-sub'>量化風控樞紐 v12</div>
        </div>
      </div>
      {page_nav("welcome")}
      <div class='hub-foot'>&copy; 2026 Trading Lab</div>
    </div>"""
    return html_page("智能諸葛亮 量化交易系統", body, head_extra=WELCOME_CSS)


# =============================================================================
# 🌐 CORS／JSON 回應工具
# =============================================================================


ADMIN_CORS_ORIGIN = _env_str("ADMIN_CORS_ORIGIN", _env_str("GATES_CORS_ORIGIN", "*"))  # narrow to your page origin


def _cors_headers():
    return {
        "Access-Control-Allow-Origin": ADMIN_CORS_ORIGIN,
        "Access-Control-Allow-Headers": "Content-Type, X-Gate-Token",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Max-Age": "3600",
        "Vary": "Origin",
    }


def _json_response(payload, status=200):
    response = jsonify(payload)
    for key, value in _cors_headers().items():
        response.headers[key] = value
    return response, status


def cors_preflight():
    return _json_response({"status": "ok"})


def _serve_static_html(path, label):
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read().replace("<head>", "<head>" + FAVICON_LINK, 1), 200, {"Content-Type": "text/html; charset=utf-8"}   # [R355] 分頁圖示
    except OSError as exc:
        print(f"⚠️ [{label}讀取失敗] {exc}", flush=True)
        return _json_response({"status": "error",
                               "message": f"{os.path.basename(path)} 不存在於部署內容中"}, 500)


# [R368] 🔮 奇門遁甲陣（占卦、測市、測人、測事；全部紙上）：頁面由奇門遁甲陣產生後放 GCS，呢度只係原樣供應。
QIMEN_PAGES = {"qimen": "qimen/web/index.html", "qimen_kb": "qimen/web/kb.html"}


def render_qimen_page(view):
    try:
        text = gcs_read_text(QIMEN_PAGES[view])
    except StorageError as exc:
        return html_page("奇門遁甲陣", f"<h1>🔮 奇門遁甲陣</h1><p class='muted'>讀取失敗：{esc(str(exc))}</p>")
    if not text:
        return html_page("奇門遁甲陣", "<h1>🔮 奇門遁甲陣</h1><p class='muted'>暫時未有內容。</p>")
    return text.replace("<head>", "<head>" + FAVICON_LINK, 1), 200, {"Content-Type": "text/html; charset=utf-8"}


# =============================================================================
# 🧭 GET 路由
# =============================================================================


def handle_get(req):
    view = req.args.get("view", "welcome")
    if view == "bazhentu" and req.args.get("format") == "json":  # [R131] 指令台通道數據
        return handle_bazhentu_api_get()
    if view == "bazhentu":                                       # [R131] 八陣圖指令台（蛇蟠陣人手掛單）
        return serve_bazhentu()
    if view == "fund_report":                                    # [R152] 📊 基金報告
        return handle_fund_report_get(req)
    if view == "strategies":                                     # [R144] 🧭 策略總表
        return handle_strategies_get(req)
    if view == "dizai":                                          # [R137] 地載陣：今日策略＋前向測試（&format=json）
        return handle_dizai_get(req)
    if view == "yunchui":                                        # [R159] ☁️ 雲垂陣（&format=json）
        return handle_yunchui_get(req)
    if view == "canary":                                         # [R160] 🐤 金絲雀（&format=json）
        return handle_canary_get(req)
    if view == "htf":                                            # [R165] 📈 HTF 每日掛單（&format=json）
        return handle_htf_get(req)
    if view == "rules":                                          # [R284] 📏 人手交易守則；[R369] &v=2 守真心法
        if str(req.args.get("v", "")).strip() == "2":
            return build_manual_notes_v2_page()
        return build_manual_rules_page()
    if view == "analyst":                                        # [R329] 📝 龍飛陣分析（全部日子）
        return handle_analyst_get(req)
    if view in ("user_notes", "user_note"):                      # 使用者 11-02：分析原文 PDF（清單／&f= 開檔）
        return handle_user_notes_get(req)
    if view in ("posts", "post"):                          # [R389] 使用者 11-19：每日九篇 PDF
        return handle_ai_posts_get(req)
    if view == "charts":                                         # [R258] 📐 分析圖（各陣分析圖／報告）
        return handle_charts_get(req)
    if view == "huyi":                                           # [R357] 🐯 虎翼（&format=json）
        return handle_huyi_get(req)
    if view == "longfei":                                        # [R201] 🐉 龍飛陣成績（&format=json）
        return handle_longfei_get(req)
    if view == "factsheet":                                      # [R132] 八陣圖策略書（投資人展示頁）
        return serve_factsheet()
    if view == "inline":                                         # [R148] 界內證掃描最新／按日摘要（JSON）
        return handle_inline_api_get(req)
    if view == "scan":                                           # [R150] 前向測試掃描（&kind=）
        return handle_scan_api_get(req)
    if view == "futu" and req.args.get("format") == "json":      # [R94] 最新 Futu 行情（&symbol= 指定代號）
        return handle_futu_api_get(req.args.get("symbol"))
    if view == "archive" and req.args.get("format") == "json":   # [R95] 按日封存，給每日彙整拉取
        return handle_archive_api_get(req)
    if view in ("futu_range", "hsi_range"):                      # [R97] 即月期貨一年波幅與最新 OHLC
        return handle_futu_range_get(req)
    if view == "es_range":                                       # [R127] ES 標普 500 期貨，同一套程式
        return handle_futu_range_get(req, default_symbol=ES_SYMBOL)
    if view == "nq_range":                                       # [R158] NQ 納指 100 期貨，同一套程式
        return handle_futu_range_get(req, default_symbol=NQ_SYMBOL)
    if view in QIMEN_PAGES:                                      # [R368] 🔮 奇門遁甲陣記錄簿／知識庫（GCS 靜態頁）
        return render_qimen_page(view)
    if view in XAU_REMOVED_VIEWS:                                # [R253] 舊 XAUUSD 頁面已移除，改由天覆陣 zhuge-xau
        return xau_moved_page()
    return render_welcome_page()


# =============================================================================
# 📈 Entry point
# =============================================================================
def log_event(message, severity="INFO", **fields):
    """One structured log line. Cloud Run turns JSON on stdout into jsonPayload
    with a real severity, so it is visible under the default "Info" filter."""
    print(json.dumps({"severity": severity, "message": message, **fields}, ensure_ascii=False, default=str), flush=True)


def _payload_summary(payload):
    m1 = payload.get("m1_ohlc") if isinstance(payload.get("m1_ohlc"), dict) else {}
    return {
        "action": payload.get("action"),
        "status_signal": payload.get("status"),
        "symbol": payload.get("symbol"),
        "equity": payload.get("equity"),
        "buy_lots": payload.get("buy_lots"),
        "sell_lots": payload.get("sell_lots"),
        "m1_time": m1.get("time"),
        "is_new_bar": m1.get("is_new_bar"),
        "ticket": payload.get("ticket"),
        "profit": payload.get("profit"),
    }


def _response_info(response):
    body, code = (response[0], response[1]) if isinstance(response, tuple) else (response, 200)
    if hasattr(body, "get_json"):
        body = body.get_json(silent=True)
    return code, (body or {}).get("status") if isinstance(body, dict) else None


# =============================================================================
# [R386] ✍️ 分析專欄：TradingView Pine Script 警報推上嚟嘅市場寬度（MMTW／S5TW），只存 GCS。
# 使用者 11-17：「Claude in Chrome 寫 pine script alert send 你需要嘅資料俾你，Upload 去 GCS」。
# =============================================================================
BREADTH_DIR = ANALYST_PREFIX + "breadth/mmtw"
BREADTH_FIELDS = ("mmtw", "s5tw", "spx", "rsp")
BREADTH_HISTORY_MAX = 3000


def _breadth_num(value):
    try:
        x = float(value)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def handle_breadth_push(payload):
    """權杖已在 _dispatch_post 驗過。date 取 payload 'date' 或 'time' 頭 10 字（YYYY-MM-DD）；
    mmtw 必須係 0-100 數字，其餘欄可缺。按日去重（同日以最新覆蓋），存 history.json 同 latest.json。"""
    day = str(payload.get("date") or payload.get("time") or "")[:10]
    if not ARCHIVE_DATE_RE.match(day):
        return jsonify({"status": "error", "message": "breadth_push: bad date"}), 422
    row = {"date": day}
    for k in BREADTH_FIELDS:
        v = _breadth_num(payload.get(k))
        if v is not None:
            row[k] = round(v, 4)
    if not (0 <= row.get("mmtw", -1) <= 100):
        return jsonify({"status": "error", "message": "breadth_push: mmtw 0-100 required"}), 422
    if "s5tw" in row and not 0 <= row["s5tw"] <= 100:
        row.pop("s5tw")
    row["received_utc"] = fmt_utc()
    row["source"] = _futu_text(payload.get("source") or "tradingview_alert", 40)

    def mutate(existing):
        kept = [r for r in (existing if isinstance(existing, list) else [])
                if isinstance(r, dict) and r.get("date") != day]
        rows = sorted(kept + [row], key=lambda r: str(r.get("date")))[-BREADTH_HISTORY_MAX:]
        return rows, len(rows)
    try:
        n = gcs_update(f"{BREADTH_DIR}/history.json", mutate, default_factory=list)
        gcs_write_text(f"{BREADTH_DIR}/latest.json", json.dumps(row, ensure_ascii=False))
    except StorageError as exc:
        log_event(f"⚠️ [寬度寫入失敗] {exc}", severity="ERROR", component="breadth")
        return jsonify({"status": "error", "message": "storage write failed"}), 503
    log_event(f"📊 [市場寬度] {day} MMTW={row['mmtw']} S5TW={row.get('s5tw')}", component="breadth")
    return jsonify({"status": "stored", "date": day, "rows": n}), 200


def _dispatch_post(payload):
    action = payload.get("action")
    token = payload.get("token")
    token_ok = isinstance(token, str) and token.strip() == GCP_SECRET_TOKEN.strip()
    # [R253] MT5 心跳／trade_result／TradingView 已移去天覆陣 zhuge-xau；本服務只收富途／CME／龍飛等推送
    if not token_ok:
        return jsonify({"status": "error", "message": "Unauthorized token"}), 403
    if action == "futu_data":                        # [R94] 本地 Futu OpenD 推上來的行情
        return handle_futu_data(payload)
    if action == "futu_pnl":                         # [R152] 本地 futu_pnl_export.py 推上來的成交／手續費／資金流水
        return handle_futu_pnl(payload)
    if action == "futu_research_upload":             # [R374] 富途數據 VM 研究數據（只准 futu/research/，只存）
        return handle_futu_research_upload(payload)
    if action == "futu_risk":                        # [R147] 本地 auto_risk.py 推上來的持倉風險（私人，只存）
        return handle_futu_risk(payload)
    if action == "cme_watchlist":                    # [R184] ib-data VM 問要抓邊啲 CME 合約
        return handle_cme_watchlist(payload)
    if action == "cme_quotes":                       # [R184] ib-data VM 推上嚟嘅 CME 延遲報價
        return handle_cme_quotes(payload)
    if action == "cme_quotes_get":                   # [R184] 使用者部機 auto_risk 讀 CME 報價
        return handle_cme_quotes_get(payload)
    if action == "inline_scan":                      # [R148] 本地 inline_push.py 推上來的界內證掃描（只存）
        return handle_inline_scan(payload)
    if action == "scan_push":                        # [R150] 本地 scan_push.py 推上來的前向測試掃描（只存）
        return handle_scan_push(payload)
    if action == "huyi_push":                        # [R357] 🐯 虎翼候選／紙上紀錄（只存）
        return handle_huyi_push(payload)
    if action == "longfei_push":                     # [R200] 🐉 龍飛陣 VM 推上嚟嘅成績（只存）
        return handle_longfei_push(payload)
    if action == "longfei_bars":                     # [R218] 龍飛陣 1 分鐘 K 線收市存檔（只存）
        return handle_longfei_bars(payload)
    if action == "breadth_push":                     # [R386] ✍️ 分析專欄 TradingView 寬度警報（MMTW，只存）
        return handle_breadth_push(payload)
    return jsonify({"status": "ignored", "message": "No handler for this payload"}), 200


@functions_framework.http
def receive_tradingview_signal(request):
    if request.method == "OPTIONS":                  # CORS preflight from the standalone page
        return cors_preflight()
    if request.method == "GET":
        return handle_get(request)
    payload = parse_payload(request)
    if payload is None:
        log_event("📥 [收到封包] 無法解碼的請求內容", severity="WARNING", component="webhook")
        return jsonify({"status": "error", "message": "Invalid bytes coding"}), 400

    summary = _payload_summary(payload)
    log_event(f"📥 [收到封包] action={summary['action']} status={summary['status_signal']} "
              f"buy={summary['buy_lots']} sell={summary['sell_lots']} m1={summary['m1_time']}",
              component="webhook", direction="in", **summary)
    started = now_ts()
    try:
        response = _dispatch_post(payload)
    except Exception as exc:
        log_event(f"💥 [處理異常] {type(exc).__name__}: {exc}", severity="ERROR", component="webhook",
                  action=summary["action"])
        raise
    code, status = _response_info(response)
    log_event(f"📤 [回應] HTTP {code} {status} ({int((now_ts() - started) * 1000)} ms)",
              severity="INFO" if code < 500 else "ERROR", component="webhook", direction="out",
              action=summary["action"], http_status=code, result=status)
    return response


# ---------------------------------------------------------------------------
# [R84] WSGI fallback so `gunicorn main:app` also works.
#
# GCP buildpacks pick the server by whether GOOGLE_FUNCTION_TARGET is set at
# build time.  Set -> `functions-framework --target=...` (normal path, the
# object below is never touched).  Unset -> `gunicorn main:app`, which used to
# abort with "Failed to find attribute 'app' in 'main'" and return 503 to the
# EA even though the module itself had imported cleanly.  Exposing `app` makes
# the same source deploy correctly either way.
# ---------------------------------------------------------------------------
def _build_wsgi_app():
    from flask import Flask, request as flask_request

    wsgi = Flask(__name__)

    def _entry(_path=""):
        return receive_tradingview_signal(flask_request)

    methods = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"]
    wsgi.add_url_rule("/", "entry_root", _entry, methods=methods)
    wsgi.add_url_rule("/<path:_path>", "entry_any", _entry, methods=methods)
    return wsgi


app = _build_wsgi_app()
