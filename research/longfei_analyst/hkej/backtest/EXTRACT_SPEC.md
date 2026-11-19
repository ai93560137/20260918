# 任務：由港股專欄 OCR 文字抽出「可驗證預測」

你會讀一批文字檔（OCR 自信報專欄「走勢縱橫」，作者筆名張公道；有 OCR 錯字，例如 擂/拓/扶=揸、末=未、花旗=美國）。
目標：把文章入面**可以用恒生指數（現貨，^HSI）歷史數據客觀驗證**嘅預測逐條抽出，寫成 JSONL。

**嚴禁**：唔好查任何價格數據、唔好上網、唔好判斷預測啱定錯——你只負責抽取。抽取要忠實，唔好替作者補充或者「拯救」模糊預測。
如果檔案唔係張公道寫（例如「投資者日記」「搏拳實錄」由其他人寫），輸出一行 {"file":..., "skip":"not_author"}。

每條預測一行 JSON，欄位：
- file：檔名
- article_date：YYYY-MM-DD（檔名前綴；信報月刊用檔名日期）
- quote：原文短句（≤80 字，照抄 OCR，包含關鍵數字）
- type：以下其一
  - "month_high_range" / "month_low_range"：某月高點／低點落喺區間。欄位 month:"YYYY-MM", lo, hi
  - "month_high_level"：某月高點會達到（或唔會超過）某水平。month, level, op:">=" 表示會升到 level 或以上；"<=" 表示唔會高過 level
  - "month_low_level"：某月低點。month, level, op:"<=" 表示會跌到 level 或以下；">=" 表示唔會低過 level（例如「有支持」）
  - "month_extreme_status"：講某月高／低點「已見／肯定為 X／未出現／在後頭」。month, which:"high"|"low", claim:"seen"|"not_yet", ref_level（如有：佢話已見嘅點數）
  - "month_shape"：某月會「先高後低」或「先低後高」。month, shape:"high_first"|"low_first"
  - "gap_fill"：裂口會補。gap_date（裂口出現日，YYYY-MM-DD，盡量由文推算），lo, hi, gap_dir:"down"|"up"（下跌裂口補 = 指數升返到 lo 以上即 hi... 只需照抄），deadline（如有「本月內」「8月底之前」寫該月最後一日，否則 null）
  - "level_target"：期間內會到某點（唔係月高低點表述）。level, dir:"up"|"down"（up=會升到 level 或以上），start:文章日期, deadline:YYYY-MM-DD（由「11月至12月」→ 12 月最後一日；「年底」→12-31；「上半年」→06-30；如完全冇時間就 null）
  - "period_range"：某段期間（季度／半年／一年）高低點區間或水平，例如「鼠年恒指高低點：31700~25540」「末季或試23100」。start, end, lo_level, hi_level（冇就 null）
  - "direction"：方向判斷（升／跌／見底／見頂／調整完結）。dir:"up"|"down", horizon_end:YYYY-MM-DD（由「未來兩周」「本周」「下半月」「今年」推算；完全冇時間就 null）, basis_close：文章引用嘅最近收市（如有）
  - "bottom_top_call"：「X 點是中期低點／浪底」「已見頂」。level, kind:"bottom"|"top", date_of_level（如有）
  - "advice"：對讀者嘅操作建議（只抽有方向嘅：低吸／買入／揸好倉／唔好沽空 → action:"buy"；沽出／減磅／造淡／唔宜入市 → action:"sell"）。instrument:"stocks"|"futures"|"both"
- confidence：原文機率字眼（例如 "肯定" "必" "機會極高" "大有機會" "可能" "或" "恐怕"）
- basis：以 "close"（收市計）或 "intraday"（日中高低）——文中有講就填，冇就 null
- note：如需要解釋點樣推算月份或日期，簡短寫

規則：
- 同一篇如有多條唔同預測，全部抽；同一句重複就一條。
- 重複幾篇都講嘅同一預測（例如連續幾週都話 25670–26050），**每篇各自抽一條**（日後按文章日期分開驗證）。
- 純描述過去（「上周高點為…」）唔抽。對過去數據嘅統計（「13個月從未連升兩個月」）唔抽。
- 「月份」：文章講「本月」就係文章日期所屬月份；但如果文章係月初第一個週一而內文講嘅明顯係上月（例如 10-05 講「9月份已經完結」），照內文。
- 信報月刊（檔名有【信報月刊】）多數講季度／半年／全年，用 period_range / direction / level_target。

輸出：用 Write 工具寫到指定 JSONL 檔（每行一個 JSON 物件，UTF-8，唔好 markdown）。完成後回覆：處理咗幾多檔、抽到幾多條、跳過邊幾檔，同埋你覺得最難判斷嘅 3 個例子。
