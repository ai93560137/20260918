"""🌌 天覆陣（XAUUSD）設定：全部由環境變數讀入。硬性風控數字喺呢度，AI 無權改。

獨立 Cloud Run 服務（暫名 zhuge-xau），同 zhuge-risk-manager 共用 bucket，只寫 XAU_PREFIX 前綴。
沿用龍飛陣 hsi_ai_trader 嘅分層：brain（Claude）／rules（純邏輯）／paper（紙上模擬）／main（HTTP）。
"""
import os


def _s(name, default):
    value = os.environ.get(name)
    return default if value is None or value.strip() == "" else value.strip()


def _f(name, default):
    try:
        return float(os.environ.get(name, default))
    except (TypeError, ValueError):
        return float(default)


def _i(name, default):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return int(default)


def _b(name, default):
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


TEAM_NAME = _s("XAU_TEAM_NAME", "天覆陣訊號書" if _s("XAU_BOOK", "claude").lower() == "signal" else "天覆陣")
TEAM_EMOJI = _s("XAU_TEAM_EMOJI", "🌌")
ZHUGE_URL = _s("ZHUGE_URL", "https://zhuge-risk-manager-1056099871997.europe-west1.run.app/").rstrip("/") + "/"   # 舊服務（導覽列連去各陣頁）
SYMBOL = _s("XAU_SYMBOL", "XAUUSD").upper()
# --- 產品表（使用者 10-21：擴展到主要外匯，一個產品一個服務；環境變數名沿用 XAU_* 係歷史原因）---
# pip：1 pip 嘅價格；digits：報價小數位；min/max_sl_pips：止損距離範圍；spread_pips：紙上模擬每張來回成本；
# quote：報價貨幣（紙上盈虧 = 價差 × 合約 × 手數，單位係 quote；quote 唔係 USD 要設 XAU_QUOTE_PER_USD 換算）；prefix：GCS 前綴；magic：EA magic
PRODUCTS = {
    "XAUUSD": {"contract": 100.0, "pip": 1.0, "digits": 2, "min_sl_pips": 2.0, "max_sl_pips": 30.0, "spread_pips": 0.30, "quote": "USD",
               "prefix": "xau/", "magic": 921, "kind": "gold",
               "desc": "spot gold CFD {symbol} on MetaTrader 5 (1 lot = 100 oz, price in US$ per oz, 1 pip = US$1)"},
    # [IDEAS #1442，使用者 11-12「#1442 白銀真倉」] 只行趨勢簿（XAU_EXECUTE=0）；合約大小以券商規格為準（未核實前用 XAU_CONTRACT_SIZE 蓋）
    "XAGUSD": {"contract": 5000.0, "pip": 0.01, "digits": 3, "min_sl_pips": 5.0, "max_sl_pips": 300.0, "spread_pips": 3.0, "quote": "USD",
               "prefix": "xag/", "magic": 951, "kind": "silver",
               "desc": "spot silver CFD {symbol} on MetaTrader 5 (1 lot = 5,000 oz, price in US$ per oz, 1 pip = US$0.01)"},
    # [IDEAS #1463，使用者 11-13「照行，SP500 0.2＋UK100 0.1，…69」] 股指差價合約：只行趨勢簿嘅月尾股債再平衡（merebal），XAU_EXECUTE=0
    "SP500": {"contract": 1.0, "pip": 1.0, "digits": 2, "min_sl_pips": 20.0, "max_sl_pips": 2000.0, "spread_pips": 0.6, "quote": "USD",
              "prefix": "idx/sp500/", "magic": 955, "kind": "index",
              "desc": "S&P 500 cash index CFD {symbol} on MetaTrader 5 (1 lot = 1 index unit, price in index points, USD)"},
    "UK100": {"contract": 1.0, "pip": 1.0, "digits": 2, "min_sl_pips": 20.0, "max_sl_pips": 3000.0, "spread_pips": 1.5, "quote": "GBP",
              "prefix": "idx/uk100/", "magic": 956, "kind": "index",
              "desc": "FTSE 100 cash index CFD {symbol} on MetaTrader 5 (1 lot = 1 index unit, price in index points, GBP)"},
    # [IDEAS #1638／#1738，使用者 11-17「用 CFD，4 手」] 恒指現金 CFD：只行趨勢簿 hkhol，XAU_EXECUTE=0；港元報價 → 服務要設 XAU_QUOTE_PER_USD＝XAU_HKD_PER_USD（7.8）
    "HK50": {"contract": 1.0, "pip": 1.0, "digits": 0, "min_sl_pips": 50.0, "max_sl_pips": 5000.0, "spread_pips": 10.0, "quote": "HKD",
             "prefix": "idx/hk50/", "magic": 958, "kind": "index",
             "desc": "Hang Seng Index cash CFD {symbol} on MetaTrader 5 (1 lot = 1 index unit, price in index points, HKD)"},
    "EURUSD": {"contract": 100000.0, "pip": 0.0001, "digits": 5, "min_sl_pips": 5.0, "max_sl_pips": 40.0, "spread_pips": 1.0, "quote": "USD",
               "prefix": "fx/eurusd/", "magic": 922, "kind": "fx",
               "desc": "EUR/USD spot forex CFD {symbol} on MetaTrader 5 (1 lot = 100,000 EUR, price in US$ per EUR, 1 pip = 0.0001)"},
    "GBPUSD": {"contract": 100000.0, "pip": 0.0001, "digits": 5, "min_sl_pips": 6.0, "max_sl_pips": 50.0, "spread_pips": 1.2, "quote": "USD",
               "prefix": "fx/gbpusd/", "magic": 923, "kind": "fx",
               "desc": "GBP/USD spot forex CFD {symbol} on MetaTrader 5 (1 lot = 100,000 GBP, price in US$ per GBP, 1 pip = 0.0001)"},
    "AUDUSD": {"contract": 100000.0, "pip": 0.0001, "digits": 5, "min_sl_pips": 5.0, "max_sl_pips": 40.0, "spread_pips": 1.0, "quote": "USD",
               "prefix": "fx/audusd/", "magic": 924, "kind": "fx",
               "desc": "AUD/USD spot forex CFD {symbol} on MetaTrader 5 (1 lot = 100,000 AUD, price in US$ per AUD, 1 pip = 0.0001)"},
    "USDJPY": {"contract": 100000.0, "pip": 0.01, "digits": 3, "min_sl_pips": 5.0, "max_sl_pips": 40.0, "spread_pips": 1.0, "quote": "JPY",
               "prefix": "fx/usdjpy/", "magic": 925, "kind": "fx",
               "desc": "USD/JPY spot forex CFD {symbol} on MetaTrader 5 (1 lot = 100,000 USD, price in JPY per US$, 1 pip = 0.01)"},
}
PRODUCT = PRODUCTS.get(SYMBOL) or {"contract": 100000.0, "pip": 0.0001, "digits": 5, "min_sl_pips": 5.0, "max_sl_pips": 40.0, "spread_pips": 1.0,
                                     "quote": "USD", "prefix": f"fx/{SYMBOL.lower()}/", "magic": 929, "kind": "fx",
                                     "desc": "spot forex CFD {symbol} on MetaTrader 5 (1 lot = 100,000 base units)"}
PIP = _f("XAU_PIP", PRODUCT["pip"])
PRICE_DIGITS = _i("XAU_PRICE_DIGITS", PRODUCT["digits"])
PRODUCT_KIND = PRODUCT["kind"]
PRODUCT_DESC = _s("XAU_PRODUCT_DESC", PRODUCT["desc"]).replace("{symbol}", SYMBOL)
QUOTE_CCY = PRODUCT["quote"]
QUOTE_PER_USD = _f("XAU_QUOTE_PER_USD", 1.0)                 # 報價貨幣兌美元（USDJPY 要設，例如 150）；USD 報價 = 1
TOKEN = _s("WEBHOOK_SECRET_TOKEN", "")                      # 同 zhuge-risk-manager 相同；心跳同指令回報都要帶
BUCKET = _s("XAU_BUCKET", "zhuge-risk-manager-bucket")
# --- 訊號書（使用者 10-21 揀方案 B：xau/TG_SIGNAL_PROPOSAL.md）---
# XAU_BOOK=signal：同一套程式另開一個服務（zhuge-xau-sig 等），GCS 前綴 <產品前綴>sig/、magic +10（931–935）；
# 原本 921–925 服務完全睇唔到訊號，做對照組。S0 階段只收訊號、解析、存檔，唔問 Opus、唔落單（EA 心跳一律 ignored）。
BOOK = _s("XAU_BOOK", "claude").lower()                     # claude（預設）| signal
SIGNAL_BOOK = BOOK == "signal"
MAIN_PREFIX = PRODUCT["prefix"]                             # 主服務前綴：訊號書讀佢嘅 m1.json 攞最新價（只讀）
PREFIX = _s("XAU_PREFIX", PRODUCT["prefix"] + ("sig/" if SIGNAL_BOOK else ""))   # 本服務只寫呢個前綴（XAUUSD xau/、外匯 fx/<symbol>/；訊號書加 sig/）

# --- 模式 ---
# EXECUTE=0（預設）：影子模式——Claude 照決策、紙上模擬、只寫 GCS，心跳回應 cmd_text 永遠空。
# EXECUTE=1：真倉——決定變成指令由 EA 執行。切換前要達到 IDEAS.md 預先登記嘅影子標準。
EXECUTE = _b("XAU_EXECUTE", False)
# 只接受呢個 MT5 登入號嘅心跳（數據＋指令）；其他登入號回 ignored。留空＝全收（影子階段）。階段 B：demo 登入號；轉真倉：真戶口登入號。
ACCOUNT = _s("XAU_ACCOUNT", "")
FOLLOW_ACCOUNT = _s("SIG_FOLLOW_ACCOUNT", "") or ACCOUNT    # [R357] 932 跟單嘅登入號（使用者 10-31：931 搬去另一戶口，932 留原戶口）；留空＝同 XAU_ACCOUNT
TEST_CMDS = _b("XAU_TEST_CMDS", False)                       # 1 = 開放 action=test_cmd（階段 B 測試清單用；真倉前要關）
# 10-23 使用者決定權杖「keep 123456」（公開）：cmd_ack 要核對 account（EA v0.38 起回報帶登入號）；
#   XAU_ACK_REQUIRE_ACCOUNT=1 時冇 account 嘅回報一律忽略（真倉開；demo 舊 EA 仍可用 0）
ACK_REQUIRE_ACCOUNT = _b("XAU_ACK_REQUIRE_ACCOUNT", False)

# --- Claude ---
PROVIDER = _s("CLAUDE_PROVIDER", "api").lower()             # api（ANTHROPIC_API_KEY，同龍飛陣一樣）| vertex（同一 GCP 專案）
MODEL = _s("CLAUDE_MODEL", "claude-opus-5-5")
EFFORT = _s("CLAUDE_EFFORT", "low")                         # M1 每分鐘一次，先用 low；影子階段量度延遲再調
GATE_MODEL = _s("GATE_MODEL", "claude-haiku-5-5")           # 冇倉時先用平價模型篩一次（龍飛陣方案 A）；留空 = 唔篩
GATE_EFFORT = _s("GATE_EFFORT", "low")
# [11-07 收緊篩選] 使用者 11-07「921 收緊 Haiku 篩選」：off（預設）｜shadow（照用原篩選決定，另外問一次嚴格版、只記錄「會唔會擋」）｜on（用嚴格版決定）
GATE_STRICT = _s("XAU_GATE_STRICT", "off").lower()
API_TIMEOUT_SEC = _f("CLAUDE_TIMEOUT_SEC", 45)              # EA WebRequest 同步等緊；影子階段量 p95 再定
VERTEX_PROJECT = _s("CLAUDE_VERTEX_PROJECT", "")
VERTEX_REGION = _s("CLAUDE_VERTEX_REGION", "global")
MAX_TOKENS = _i("CLAUDE_MAX_TOKENS", 8000)                  # 思考 token 計入；太細會截斷
KEY_EXPIRES_UTC = _s("ANTHROPIC_KEY_EXPIRES_UTC", "2026-12-31 14:00")   # API key 到期（使用者 10-20 建）；到期前 14 日頁面警告＋Telegram 每日一次
KEY_WARN_DAYS = _i("ANTHROPIC_KEY_WARN_DAYS", 14)

# --- 硬性風控（AI 無權超越）---
LOTS = _f("XAU_LOTS", 0.01)
MAX_LOTS = _f("XAU_MAX_LOTS", 0.10)
RISK_SIZING = _b("XAU_RISK_SIZING", False)                 # [R363] 按風險計手數（使用者 11-01，921／931／932／933／934 全部）；開咗取代固定手數同階梯
RISK_PCT = _f("XAU_RISK_PCT", 1.0)                          # 每張風險＝戶口權益幾多 %
RISK_FALLBACK_LOTS = _f("XAU_RISK_FALLBACK_LOTS", 0.05)     # 權益讀唔到時用返嘅固定手數
LOTS_LADDER = _b("XAU_LOTS_LADDER", False)                 # [R346] 手數階梯：每次全部平倉賺 +LOTS_STEP、蝕 −LOTS_STEP，夾喺 LOTS_MIN–MAX_LOTS；起點 XAU_LOTS（使用者 10-27 0.05→0.10）
LOTS_MIN = _f("XAU_LOTS_MIN", LOTS)
LOTS_STEP = _f("XAU_LOTS_STEP", 0.01)
LOTS_MILESTONE = _i("XAU_LOTS_MILESTONE", 0)              # [R349] 已達成里程碑數 0–4（MILESTONES M1–M4；總指揮 env set、使用者批）→ 升級上限 LOTS_MILESTONE_CAPS[n-1]；0＝上限係起點（使用者 10-28「達到里程碑先增加」）
LOTS_MILESTONE_CAPS = tuple(float(x) for x in _s("XAU_LOTS_MILESTONE_CAPS", "0.06,0.07,0.08,0.10").split(",") if x.strip())   # [R349] M1→0.06、M2→0.07、M3→0.08、M4→0.10
MIN_SL_PIPS = _f("XAU_MIN_SL_PIPS", PRODUCT["min_sl_pips"])  # 止損距離範圍（pip；XAUUSD 1 pip = 1 美元）
MAX_SL_PIPS = _f("XAU_MAX_SL_PIPS", PRODUCT["max_sl_pips"])
MIN_SL_USD = _f("XAU_MIN_SL_USD", MIN_SL_PIPS * PIP)        # 同一範圍以價格單位表示（名稱沿用）
MAX_SL_USD = _f("XAU_MAX_SL_USD", MAX_SL_PIPS * PIP)
MODIFY_MIN_DIST_USD = _f("XAU_MODIFY_MIN_DIST_USD", MIN_SL_USD + PRODUCT["spread_pips"] * PIP + PIP)   # [R340] UPDATE_STOP 新止損離現價最少幾多（價格單位）：經紀 stops level ≈ 最小止損距離，再加點差＋1 pip 緩衝；太貼就夾到呢個距離，夾完唔比現止損緊就唔發 modify（10-26／27 EURUSD E1／E3 Opus 追到 5 pip，EA 拒 18 次 invalid stops）
CHASE_BLOCK = _b("XAU_CHASE_BLOCK", PRODUCT["kind"] == "gold")   # [R351] M1 硬規則（使用者 10-30 批）：急跌後反抽沽／急升後回落買一律擋；黃金預設開，外匯數字未校準預設關
CHASE_WINDOW_MIN = _i("XAU_CHASE_WINDOW_MIN", 15)            # 回望幾多根 M1（含啱啱收盤嗰根）
CHASE_MOVE_USD = _f("XAU_CHASE_MOVE_USD", 6.0 * PIP)         # 窗內先高後低（買：先低後高）幅度 ≥ 呢個先算急跌／急升
CHASE_BACK_USD = _f("XAU_CHASE_BACK_USD", 3.0 * PIP)         # 決策價離該低位（買：高位）≥ 呢個＝已反抽，擋
SL_COOLDOWN_MIN = _i("XAU_SL_COOLDOWN_MIN", 15)              # [R355] #145 P2（使用者 10-30「提早判」）：止損平倉後 N 分鐘內唔准同方向再開（0＝關）
MAX_ENTRY_SLIP = _f("XAU_MAX_ENTRY_SLIP", 1.5 * PIP if PRODUCT["kind"] == "gold" else 0.0)   # [R355] #145 P3：open 指令帶 px=決策價｜dev=；EA v0.41 見不利偏離 > dev 唔開（0＝唔帶）
STOP_TIGHTEN_ONLY = _b("XAU_STOP_TIGHTEN_ONLY", True)       # [R354] UPDATE_STOP 只准收緊（10-30 L26 AI「止損放闊至6美元」放鬆 0.90 冇被擋）；硬性風控，AI 無權改
SLTP_WIDEN = max(1.0, _f("XAU_SLTP_WIDEN", 1.0))               # [R367] IDEAS #212（使用者 11-02「而家直接更新用新方法」）：921 開倉時 AI 止蝕／止賺距離（由決策價計）× k；按風險計手數用放闊後止蝕，即手數 ÷k、風險金額唔變；1.0＝唔變；只 921（XAU_BOOK=claude），訊號書 931 唔受影響
H4_TREND_FILTER = _s("XAU_H4_TREND_FILTER", "off").lower()   # [R368] 921 逆 H4 過濾：off（預設，唔變）／long（H4 EMA50 斜率向下唔准做多；使用者 11-02 揀）／both（再加向上唔准做空）；訊號書唔受影響
H4_LOOKBACK_DAYS = _i("XAU_H4_LOOKBACK_DAYS", 30)          # [R368] 合成 H4 讀幾多日 M1
MIN_CONFIDENCE = _f("XAU_MIN_CONFIDENCE", 0.6)              # 開倉要嘅最低信心
MAX_TRADES_PER_DAY = _i("XAU_MAX_TRADES_PER_DAY", 0)        # 0 = 唔限（紐約交易日計）
MAX_HOLD_MIN = _i("XAU_MAX_HOLD_MIN", 1440)                 # 最長持倉，到時程式強制平倉（安全網）
LONG_ONLY = _b("XAU_LONG_ONLY", False)                      # 影子階段兩邊都記錄；實倉前使用者決定
MAGIC = _i("XAU_MAGIC", PRODUCT["magic"] + (10 if SIGNAL_BOOK else 0))   # XAUUSD 921（V23 用 920）、EURUSD 922、GBPUSD 923、AUDUSD 924、USDJPY 925；訊號書 +10（931–935）
# --- 風控階梯（RISK_LADDER §6c，PR #237；使用者 10-20：「龍飛陣，沒有硬鎖，這個概念可以刪除」）---
# 百分比對本金；本金只放 GCS xau/control.json principal_hkd，唔入 repo。日蝕只計天覆陣自己嘅單。
# 日蝕 −3% → PAUSE（停開新倉）、−6% → 平倉＋STOP；兩者紐約 17:00 換日自動返 RUN。
# 保證金水平（全戶口，EA 回報）< 300%（夜盤 ×1.5）→ PAUSE，回升自動解；< 200%／< 150% 只發 Telegram。
# 累計虧損 25% → PAUSE（換日自動返 RUN，當日事件）；高水位回撤 10%／20% 只發 Telegram。冇任何要人手解鎖嘅狀態；STOP 只由日蝕 −6% 或使用者設。
DAILY_LOSS_PAUSE_PCT = _f("XAU_DAILY_LOSS_PAUSE_PCT", 3.0)
DAILY_LOSS_STOP_PCT = _f("XAU_DAILY_LOSS_STOP_PCT", 6.0)
MARGIN_PAUSE_PCT = _f("XAU_MARGIN_PAUSE_PCT", 300.0)
MARGIN_ALERT_PCTS = (_f("XAU_MARGIN_ALERT1_PCT", 200.0), _f("XAU_MARGIN_ALERT2_PCT", 150.0))
DD_ALERT_PCTS = (_f("XAU_DD_ALERT1_PCT", 10.0), _f("XAU_DD_ALERT2_PCT", 20.0))        # 對高水位回撤，只提示
# 累計虧損 ≥ 25%（使用者 10-20 揀 A）：PAUSE＋Telegram，紐約換日自動 RUN；觸發係「當日事件」——由 <25% 升到 ≥25% 嗰下先觸發，
# 換日後仍 ≥25% 都照開新倉，要跌返落 25% 以下再升穿先會再停。XAU_CUM_LOSS_RETRIGGER=daily 改為每日只要 ≥25% 就再 PAUSE。
CUM_LOSS_PAUSE_PCT = _f("XAU_CUM_LOSS_PAUSE_PCT", 25.0)
# [11-07 HWM-C] 使用者 11-07 揀選項 C（xau/HWM_STOP_OPTIONS.md）戶口層：天覆陣合計（本金＋天覆陣 magic 已實現＋浮動）由高水位回撤 ≥ XAU_DD_STOP_PCT
#   → 停開新倉（pause_kind "hwm"）。權益唔會自己返高水位，所以唔會自動解；要使用者批改 XAU_HWM_START（高水位由當時權益重新起計）。0＝唔設（預設）。
DD_STOP_PCT = _f("XAU_DD_STOP_PCT", 0.0)
HWM_START = _s("XAU_HWM_START", "")          # 任何非空值；同 control.json hwm_start 唔同就將高水位重設為當時權益（轉實倉日、觸發後重開都用呢個）
CUM_LOSS_RETRIGGER = _s("XAU_CUM_LOSS_RETRIGGER", "edge").lower()                    # edge | daily
NIGHT_MULT = _f("XAU_NIGHT_MULT", 1.5)                      # 夜盤（紐約 18:00–02:00 ET）PAUSE 線 ×1.5
DATA_BLOCK_HOURS = _f("DATA_BLOCK_HOURS", 4.0)                # [R348] 美國高影響數據前幾多小時唔開新倉（GCS ops/us_data_calendar.json；0＝關）。使用者 10-28「數據之前4小時不入市」
HKD_PER_USD = _f("XAU_HKD_PER_USD", 7.8)
SPREAD_USD = _f("XAU_SPREAD_USD", PRODUCT["spread_pips"] * PIP)   # 紙上模擬每張來回成本（點差，價格單位）

# --- 數據 ---
M1_MAX = _i("XAU_M1_MAX", 400)                              # ≈ 6.7 小時（要 ≥ 315 根先砌到 20 根 M15）
BARS_ARCHIVE = _i("XAU_BARS_ARCHIVE", 1)                     # [R345] 每根新 M1 存入 <PREFIX>bars/<UTC 日>.jsonl（全日 K 線，EURUSD 即日回測用；0＝關）
SERVER_TZ_RULE = _s("XAU_SERVER_TZ_RULE", "ny")                    # [R362] 券商伺服器時區規則：ny＝UTC+2，美國夏令時期間 UTC+3（UltimaMarkets）；off＝照舊用心跳時間估
M15_MIN_BARS = 20                                            # Claude 決策要 ≥ 20 根 M15
M15_MAX = _i("XAU_M15_MAX", 200)                            # ≈ 50 小時
M15_OLDER_MAX = _i("XAU_M15_OLDER_MAX", 160)                # prompt 嘅「整點前 M15」固定攞最後 160 根（≈40 小時）：
                                                             # 10-23 慳成本 G——之前攞晒 <hour0 嘅全部，M15 清單封頂 200 根，每 15 分鐘最舊一根跌出就令 1h 快取段（連後面 M1 段）全部重寫
M1_GAP_RESET_SEC = _i("XAU_M1_GAP_RESET_SEC", 30 * 60)
CONTRACT_SIZE = _f("XAU_CONTRACT_SIZE", PRODUCT["contract"])   # XAUUSD 1 手 = 100 盎司；外匯 1 手 = 100,000
DECISION_LOG_MAX = 300

# 每百萬 token 美元（估算用；cache_write ≈ 輸入 ×1.25）
PRICES = {
    "claude-opus-5-5": (4.0, 20.0, 0.20),
    "claude-sonnet-5-5": (2.0, 10.0, 0.20),
    "claude-haiku-5-5": (0.10, 0.50, 0.01),
    "claude-fable-5-1": (10.0, 50.0, 0.25),
}

# --- 訊號書入口（S0；只喺 SIGNAL_BOOK 生效）---
# VM 監聽程式用 TG_SIGNAL_INGEST_SECRET 做 HMAC-SHA256 簽名（標頭 X-Sig-Ts、X-Sig-Signature，內容 = f"{ts}.{原始 body}"），
# 唔用 WEBHOOK_SECRET_TOKEN（已等於公開，handoff §6.4b）。密鑰由使用者喺 Cloud Run 控制台填，唔經對話。
SIG_INGEST_SECRET = _s("TG_SIGNAL_INGEST_SECRET", "")
SIG_MAX_SKEW_SEC = _i("SIG_MAX_SKEW_SEC", 300)               # 簽名時間戳最多差幾秒（防重播）
SIG_RATE_PER_MIN = _i("SIG_RATE_PER_MIN", 30)                # 每個容器每分鐘最多幾個請求（超過回 429）
SIG_MAX_BODY = _i("SIG_MAX_BODY", 16000)                     # body 上限 bytes
SIG_TTL_MIN = _i("SIG_TTL_MIN", 30)                          # 訊號有效分鐘（由訊息時間起計）
SIG_MERGE_SEC = _i("SIG_MERGE_SEC", 60)                      # [R343] 同一頻道幾秒內連續訊息合併解析（只喺單條判 invalid 時先試；0＝關）。10-27 黃金戰鬥機一條訊號拆兩條（「BUY」／入場區 SL TP）逐條都 invalid
SIG_PRICE_MAX_AGE_SEC = _i("SIG_PRICE_MAX_AGE_SEC", 300)     # 主服務最新 M1 最舊可接受幾秒，再舊就標 unverified
SIG_MAX_DRIFT = _f("SIG_MAX_DRIFT", MAX_SL_USD)               # 入場區離現價最多幾多（價格單位；預設 = 止損上限）
SIG_MAX_SL = _f("SIG_MAX_SL", MAX_SL_USD * 2)                 # 訊號止損距離上限（價格單位；只用嚟判斷訊號係咪合理，唔係落單止損）
SIG_PARSE_MODEL = _s("SIG_PARSE_MODEL", GATE_MODEL or "claude-haiku-5-5")
SIG_FILL_TOL = _f("SIG_FILL_TOL", SPREAD_USD)              # 計頻道準確度：限價入場區容許幾多誤差（頻道報價同 Ultima 唔同、買價＝賣價＋點差）
SIG_ASSUME_SYMBOL = _b("SIG_ASSUME_SYMBOL", True)            # 訊息冇寫商品就當本產品（使用者 10-21：頻道淨係出 XAUUSD）；入場離現價檢查會擋走其他商品
SIG_RECENT_MAX = 100
# S1（總指揮 10-21 轉達使用者「訊號書都要落單」）：SIG_DECIDE=1 先處理 EA 心跳（magic 931 圖表）同問 Claude；
# 只喺有有效訊號（未過期）或者有倉時先問；開倉一定要引用有效訊號。落唔落單照舊由 XAU_EXECUTE 決定（demo 先）。
SIG_DECIDE = _b("SIG_DECIDE", False)
# [R353] 931 S1 開新倉開關：使用者 10-30 先講「931 留畀規則學生」、之後改口「不用停」→ 預設開（S1 照舊，參考 7713）；
# 規則學生過門檻（IDEAS #146，11-25）後再定 931 點用。要停 S1 用 SIG_S1_OPEN=0，**唔好用 SIG_DECIDE=0**（規則學生靠 931 心跳推動，會一齊停）。
SIG_S1_OPEN = _b("SIG_S1_OPEN", True)
SIG_MAX_IN_PROMPT = _i("SIG_MAX_IN_PROMPT", 5)
# S1 demo 落單（使用者 10-22 批）：只參考指定頻道（頻道 id 尾 4 位，逗號分隔；空＝全部）；其他頻道只當「附和」計數
SIG_REFERENCE_CHANNELS = tuple(x.strip()[-4:] for x in _s("SIG_REFERENCE_CHANNELS", "").split(",") if x.strip())
# 收到／決策時價已經過咗 TP1、或者已經向有利方向走咗 ≥ SIG_LATE_R × 止損距離 → 當過期（90 日回測：該頻道 44% 訊號出時價已過 TP1）
SIG_LATE_R = _f("SIG_LATE_R", 1.0)
SIG_AGREE_MIN = _i("SIG_AGREE_MIN", 30)                      # 幾多分鐘內另一個頻道同方向算「附和」
# 跟單（使用者 10-22 批「CTC 0.01 手執銀仔落 demo」；IDEAS #123）：只限指定頻道（尾 4 位；空＝關）、固定手數、TP1 全平、用頻道原 SL、獨立 magic
FOLLOW_CHANNELS = tuple(x.strip()[-4:] for x in _s("SIG_FOLLOW_CHANNELS", "").split(",") if x.strip())
CHANNEL_NAMES = dict((k.strip()[-4:], v.strip()) for k, _, v in (x.partition(":") for x in _s("SIG_CHANNEL_NAMES", "5231:CTC,7713:DAN,0342:GoldBrother,5117:黃金戰鬥機").split(",")) if k.strip() and v.strip())   # [R350] 頻道尾號 → 名稱（MT5 註解「跟單CTC」）
FOLLOW_MAGIC = _i("SIG_FOLLOW_MAGIC", MAGIC + 1)             # 931 → 932（EA InpBotMagics 已包 931–935，計入戶口總階梯）
FOLLOW_LOTS = _f("SIG_FOLLOW_LOTS", 0.01)
FOLLOW_LOTS_LADDER = _b("SIG_FOLLOW_LOTS_LADDER", LOTS_LADDER)   # [R346] 跟單（932）自己一個級數；預設跟 XAU_LOTS_LADDER
FOLLOW_LOTS_MIN = _f("SIG_FOLLOW_LOTS_MIN", FOLLOW_LOTS)
FOLLOW_LOTS_MILESTONE = _i("SIG_FOLLOW_LOTS_MILESTONE", 0)    # [R349] 932 自己計已達成里程碑數（唔跟 921）
FOLLOW_MAX_LOTS = _f("SIG_FOLLOW_MAX_LOTS", MAX_LOTS)
# 10-23 DAN 第一張跟單：市價 BUY 時 TP1 只差 0.5 美元、SL 差 9.5 → 加「剩餘空間」下限：
#   現價到 TP1 ≥ SIG_FOLLOW_MIN_TP（價格單位；DAN TP1 步距 3、CTC 4–6，唔受影響），另外同 S1 一樣用 signals.is_late 略過「走咗」嘅限價訊號
FOLLOW_MIN_TP = _f("SIG_FOLLOW_MIN_TP", 2.0 if PRODUCT["digits"] == 2 else 0.0004)
# 10-23 使用者「逐級鎖，唔用 shadow，真」：呢啲頻道（尾 4 位）嘅跟單出場用逐級鎖——開倉 TP 掛最後一級，到 TP1 止損移保本，
#   之後每到 TP(k) 止損移到 TP(k−1)，只准收緊；其他頻道維持 TP1 全平。例 SIG_FOLLOW_LADDER_CHANNELS=7713（DAN）
FOLLOW_LADDER_CHANNELS = tuple(x.strip()[-4:] for x in _s("SIG_FOLLOW_LADDER_CHANNELS", "").split(",") if x.strip())
FOLLOW_LADDER_BUF = _f("SIG_FOLLOW_LADDER_BUF", 0.0)          # 鎖位再退幾多（價格單位；0＝剛好保本／上一級）
# 10-24 使用者「加『唔跟未到入場價』規則，倫敦時段都避」（CTC 入場點分析：提案 §27——收到時價仍未到入場價嗰 45% 係 −1.08 美元／張；倫敦 07–12 UTC −1.61／張）
#   SIG_FOLLOW_SKIP_UNREACHED_CHANNELS：呢啲頻道收到時現價仍喺入場價嘅反向（離 ≥ SIG_FOLLOW_UNREACHED_TOL）就略過，唔等限價；DAN 限價區設計上係反向 4±2，唔適用
#   SIG_FOLLOW_AVOID_HOURS：頻道:起-止（UTC 整點，止不含），逗號分隔多個；呢段時間收到嘅訊號略過。空＝關
FOLLOW_SKIP_UNREACHED_CHANNELS = tuple(x.strip()[-4:] for x in _s("SIG_FOLLOW_SKIP_UNREACHED_CHANNELS", "5231").split(",") if x.strip())
FOLLOW_UNREACHED_TOL = _f("SIG_FOLLOW_UNREACHED_TOL", 0.3 if PRODUCT["digits"] == 2 else 0.00003)
FOLLOW_AVOID_HOURS = _s("SIG_FOLLOW_AVOID_HOURS", "5231:07-12")
# 學徒計劃階段 0／1（使用者 10-22 批；xau/DAN_APPRENTICE.md、IDEAS #122）：特徵快照（永遠開）、規則學生（免費）、Claude 學生（XAU_SHADOW=1 先問 Opus）
STUDENT = _b("XAU_STUDENT", True)
SHADOW = _b("XAU_SHADOW", False)
SHADOW_HOURS_UTC = _s("XAU_SHADOW_HOURS_UTC", "01-07,12-15")       # DAN 活躍時段（§18）
SHADOW_INTERVAL_MIN = _i("XAU_SHADOW_INTERVAL_MIN", 30)
STUDENT_WINDOW_MIN = _i("XAU_STUDENT_WINDOW_MIN", 30)               # 訊號到之前幾多分鐘內嘅判斷先算「交咗卷」
STUDENT_ZONE_TOL = _f("XAU_STUDENT_ZONE_TOL", 3.0)                  # 入場區中位差 ≤3 美元算命中
STUDENT_R_TARGET = _f("XAU_STUDENT_R_TARGET", 2.0)                  # 學生自己成績：2R 全平
STUDENT_COST = _f("XAU_STUDENT_COST", SPREAD_USD + 0.2)             # 10-24 使用者批：學生自己成績用實際成交價計 R，每張扣點差＋滑價 0.2（美元／盎司）
# [R358] 規則學生真倉（使用者 10-31 揀 A：用新 magic 933，同 931 S1 分開成交簿；「先準備定、判定成功之後就可以開始」）——預設關。
#   只准 SIG_STUDENT_LIVE_RULES 列明、已過 IDEAS #146 門檻嘅規則（例 rule:rev15；11-11 判 rev15、11-25 判 level）；空＝一條都唔落。
STUDENT_LIVE = _b("SIG_STUDENT_LIVE", False)
STUDENT_MAGIC = _i("SIG_STUDENT_MAGIC", MAGIC + 2)                   # 931 → 933（EA InpBotMagics 931–935 已包）
STUDENT_LIVE_RULES = tuple(("rule:" + x.strip().removeprefix("rule:")) for x in _s("SIG_STUDENT_LIVE_RULES", "").split(",") if x.strip())
STUDENT_ACCOUNT = _s("SIG_STUDENT_ACCOUNT", "") or ACCOUNT           # 預設同 931 一個戶口
STUDENT_LOTS = _f("SIG_STUDENT_LOTS", 0.05)
STUDENT_LOTS_LADDER = _b("SIG_STUDENT_LOTS_LADDER", False)           # 手數階梯（同 932 一樣：賺 +LOTS_STEP、蝕 −LOTS_STEP）
STUDENT_LOTS_MIN = _f("SIG_STUDENT_LOTS_MIN", STUDENT_LOTS)
STUDENT_MAX_LOTS = _f("SIG_STUDENT_MAX_LOTS", STUDENT_LOTS)          # 預設唔升（上限＝起點），要升使用者另批
STUDENT_DAY_STOP_HKD = _f("SIG_STUDENT_DAY_STOP_HKD", 5000.0)        # 933 自己當日（EA 伺服器日、自己 magic）蝕到呢個數就停開新倉；0＝唔設（使用者 10-31 定 5000）
STUDENT_TTL_MIN = _i("SIG_STUDENT_TTL_MIN", 30)                      # 學生出區之後幾多分鐘內未入到入場區就放棄
STUDENT_MAX_CONCURRENT = _i("SIG_STUDENT_MAX_CONCURRENT", 1)         # 同戶口 931＋933 同時最多幾張倉（含排緊嘅開倉）


def _struct(raw):
    """[11-07 E6S4] "rev15:6,2,4,1;rev15x:6,2,4,1" → {"rule:rev15": (E, Z, S, RT)}；格式錯嗰項略過。"""
    out = {}
    for item in (raw or "").split(";"):
        if ":" not in item:
            continue
        k, v = item.rsplit(":", 1)
        try:
            e, z, sl, rt = (float(x) for x in v.split(","))
        except ValueError:
            continue
        if min(e, z, sl, rt) >= 0 and sl > 0 and rt > 0:
            out["rule:" + k.strip().removeprefix("rule:")] = (e, z, sl, rt)
    return out


# [11-07 E6S4] 使用者 11-07：rev15 E6S4 下星期上 933 實倉（IDEAS #160 前向 66 張 +0.241R 達標）。只改 933 真倉用嘅入場區／SL／TP：
#   以學生出區時現價為基準，入場中位＝現價向有利方向退 E、區 ±Z、SL＝中位外 S、TP＝中位 + RT×S（同 research/student_offline/fit_rules.simulate）。
#   學生影子成績（student.py）唔變。空＝照舊用學生自己結構（預設）。
STUDENT_STRUCT = _struct(_s("SIG_STUDENT_STRUCT", ""))
# [11-07 HWM-C] 選項 C 策略層：933 由 SIG_STUDENT_HWM_START（UTC 日期 YYYY-MM-DD）起計成交簿 R：累計 ≤ −SIG_STUDENT_STOP_R
#   或由策略高位回撤 ≥ SIG_STUDENT_DD_R → 停開新倉（唔自動解；使用者批改 START 先重開）。START 空＝唔設。
STUDENT_HWM_START = _s("SIG_STUDENT_HWM_START", "")
STUDENT_STOP_R = _f("SIG_STUDENT_STOP_R", 8.0)
STUDENT_DD_R = _f("SIG_STUDENT_DD_R", 10.0)
# [R361] H1 回調策略真倉（IDEAS #162 G7；使用者 11-01「H1 回調星期一用真倉」→ 新 magic 934，覆蓋 #163 影子前向）。預設關。
G7_LIVE = _b("SIG_G7_LIVE", False)
G7_MAGIC = _i("SIG_G7_MAGIC", MAGIC + 3)                             # 931 → 934（EA InpBotMagics 931–935 已包）
G7_ACCOUNT = _s("SIG_G7_ACCOUNT", "") or ACCOUNT                     # 預設同 931 一個戶口
G7_LOTS = _f("SIG_G7_LOTS", 0.05)                                    # 固定手數（冇階梯）
G7_MAX_LOTS = _f("SIG_G7_MAX_LOTS", MAX_LOTS)                        # [R363] 按風險計手數嘅硬上限
G7_RSI_TH = _f("SIG_G7_RSI_TH", 35.0)                                # H1 RSI(14) 跌穿呢個買／升穿 100−呢個沽
G7_SL_ATR = _f("SIG_G7_SL_ATR", 1.5)                                 # SL＝K×H1 ATR(14)
G7_TP_R = _f("SIG_G7_TP_R", 2.0)                                     # TP＝R 倍止損距離
G7_HOLD_H = _f("SIG_G7_HOLD_H", 72.0)                                # 時間止蝕（小時），到鐘市價平倉
G7_SIGNAL_TTL_MIN = _i("SIG_G7_SIGNAL_TTL_MIN", 15)                   # H1 收盤後幾多分鐘內先入（遲咗就放棄，唔追）
G7_LOOKBACK_DAYS = _i("SIG_G7_LOOKBACK_DAYS", 30)                    # 合成 H1／H4 讀幾多日 M1（經紀 bars／MT5 歷史）
G7_DAY_STOP_HKD = _f("SIG_G7_DAY_STOP_HKD", 5000.0)                  # 934 當日蝕到呢個數停開新倉；0＝唔設
G7_ACCOUNT_MAX = _i("SIG_G7_ACCOUNT_MAX", 3)                          # 同戶口（931＋933＋934）合共最多幾張倉（含排緊開倉）
# [R364] 組合 A 單倉真倉（IDEAS #183／#186；使用者 11-01：magic 935、同時 1 張、戶口 …69、每張 1% 上限 0.01 手）。預設關。
COMBO_LIVE = _b("SIG_COMBO_LIVE", False)
COMBO_MAGIC = _i("SIG_COMBO_MAGIC", MAGIC + 4)                       # 931 → 935（EA InpBotMagics 931–935 已包）
COMBO_ACCOUNT = _s("SIG_COMBO_ACCOUNT", "") or ACCOUNT               # 預設同 931（…69）
COMBO_RISK_PCT = _f("SIG_COMBO_RISK_PCT", 1.0)                       # 每張風險＝權益幾多 %（唔夠 0.01 手就照開 0.01）
COMBO_MAX_LOTS = _f("SIG_COMBO_MAX_LOTS", 0.01)                      # 手數硬上限
COMBO_FLOOR_MAX_PCT = _f("SIG_COMBO_FLOOR_MAX_PCT", 10.0)            # 0.01 手風險超過權益呢個 % 就唔開
COMBO_DAY_STOP_HKD = _f("SIG_COMBO_DAY_STOP_HKD", 5000.0)            # 935 當日蝕到呢個數停開新倉
COMBO_ACCOUNT_MAX = _i("SIG_COMBO_ACCOUNT_MAX", 3)                   # 同戶口（931＋933＋934＋935）合共最多幾張倉
COMBO_SIGNAL_TTL_MIN = _i("SIG_COMBO_SIGNAL_TTL_MIN", 30)            # 收市後第一根 K 線開咗幾多分鐘內先入
COMBO_SEED_DAYS = _i("SIG_COMBO_SEED_DAYS", 600)                     # H1 快取要幾多日（D1 SMA200 要 200 根交易日＋SAR 預熱；420 日唔夠）
COMBO_PARAM_YEAR = _i("SIG_COMBO_PARAM_YEAR", 2026)                  # 參數年份；同今年唔一樣就唔開（#184 每年重揀）

# [IDEAS #1003] AI 揀入場（使用者 11-07「AI 入場，用另一個戶口，真倉比對」→「A。開新 idea，隨時真倉」）：
#   規則學生（預設 rev15）每次出區 → 叫 AI 揀入場價、SL、TP（或者唔做）；影子記錄＋前向（research/student_offline/ai_entry_forward.py）同 E6S4 並排。
#   實倉用新 magic（931 → 936）、獨立開關 SIG_AIENTRY_EXECUTE、固定 0.01 手、策略層停線 C；預設全關。
AIENTRY = _b("SIG_AIENTRY", False)                                   # 影子（問 AI、記錄計劃）；關＝唔問 AI、唔記錄
AIENTRY_RULES = tuple("rule:" + x.strip().removeprefix("rule:") for x in _s("SIG_AIENTRY_RULES", "rev15").split(",") if x.strip())
AIENTRY_MAGIC = _i("SIG_AIENTRY_MAGIC", MAGIC + 5 if SIGNAL_BOOK else 0)   # 931 → 936（EA 圖用 magic 936；InpBotMagics 要加 936 先計入戶口總階梯）
AIENTRY_ACCOUNT = _s("SIG_AIENTRY_ACCOUNT", "")                      # 實倉戶口（使用者揀；空＝唔核戶口）
AIENTRY_MODEL = _s("SIG_AIENTRY_MODEL", "") or MODEL
AIENTRY_LOTS = _f("SIG_AIENTRY_LOTS", 0.01)                          # 固定手數（唔用階梯、唔按風險加注）
AIENTRY_TTL_MIN = _i("SIG_AIENTRY_TTL_MIN", 30)                      # 計劃有效時間：咁耐未掂入場價就放棄
AIENTRY_MAX_DIST = _f("SIG_AIENTRY_MAX_DIST", 15.0)                  # 入場價離出區價最多幾遠（美元）
AIENTRY_SL_MIN = _f("SIG_AIENTRY_SL_MIN", 2.0)                       # 止蝕距離（入場價→SL）下限／上限（美元）
AIENTRY_SL_MAX = _f("SIG_AIENTRY_SL_MAX", 15.0)
AIENTRY_HWM_START = _s("SIG_AIENTRY_HWM_START", "")                  # 策略層停線 C 起計日（YYYY-MM-DD）；空＝唔計
AIENTRY_STOP_R = _f("SIG_AIENTRY_STOP_R", 8.0)
AIENTRY_DD_R = _f("SIG_AIENTRY_DD_R", 10.0)
AIENTRY_EXECUTE = _b("SIG_AIENTRY_EXECUTE", False)                   # 936 落實倉開關（同 931–935 一樣要 XAU_EXECUTE=1 先生效）

# [11-07 每書獨立開關] 使用者 11-07「931、932、933、934、935 全部用獨立開關」：訊號書（zhuge-xau-sig）每本書自己一個落實倉開關，
#   真倉＝XAU_EXECUTE=1 **而且** 該書開關=1（兩個都要）；預設全部 0 → 只開 XAU_EXECUTE 唔會有任何書落單。
#   非訊號書（921／922…）唔受影響，照舊只睇 XAU_EXECUTE。
S1_EXECUTE = _b("SIG_S1_EXECUTE", False)              # 931 S1 頻道訊號
FOLLOW_EXECUTE = _b("SIG_FOLLOW_EXECUTE", False)      # 932 跟單
STUDENT_EXECUTE = _b("SIG_STUDENT_EXECUTE", False)    # 933 規則學生
G7_EXECUTE = _b("SIG_G7_EXECUTE", False)              # 934 G7 H1 回調
COMBO_EXECUTE = _b("SIG_COMBO_EXECUTE", False)        # 935 組合 A
BOOK_EXECUTE = {MAGIC: S1_EXECUTE, FOLLOW_MAGIC: FOLLOW_EXECUTE, STUDENT_MAGIC: STUDENT_EXECUTE,
                G7_MAGIC: G7_EXECUTE, COMBO_MAGIC: COMBO_EXECUTE, AIENTRY_MAGIC: AIENTRY_EXECUTE} if SIGNAL_BOOK else {}


def book_live(magic=None):
    """呢本書而家係咪真倉（指令會送去 EA）。magic 預設本服務（訊號書＝931 S1）。"""
    if not EXECUTE:
        return False
    if not SIGNAL_BOOK:
        return True
    return bool(BOOK_EXECUTE.get(MAGIC if magic is None else magic, False))

# --- 慳成本（使用者 10-21 揀「穩陣 A+F+D」；xau/COST_PLAN.md）---
# A：決策嘅「產品＋整點前 M15」快取段用 1h（一個鐘先變一次），整點前 M1 段仍然 5m；system 本身已經 1h
CACHE_TTL_STABLE = _s("CACHE_TTL_STABLE", "1h")
# 10-23 晚：M1 段（整點前 M1，每個鐘先變一次）由 5m 改 1h。10-23 實數：Haiku 篩走＋H 規則令 Opus 調用相隔常 >5 分鐘，5m 段 62 次重寫（$0.49）；
#   1h 寫 $8/M 但每個鐘只寫一次（23×1,596 tok ≈ $0.29）→ 每日慳約 $0.15（XAU）／$0.02（EUR）。退回：CACHE_TTL_M1=5m
CACHE_TTL_M1 = _s("CACHE_TTL_M1", "1h")
# 10-23 使用者「做 1 至 4 … Opus 唔講話」：即時段（每次都要重新讀、$4/M）由 ≈1,960 tok 壓到 ≈1,300：
#   ① 風控常數（手數、止損上下限、信心門檻、日上限、最長持倉）搬入 product（1h 快取段）；② recent_decisions 6 → 3；
#   ③ 本小時 M1 時間欄改「本小時第幾分鐘」（0–59，唔再 10 位 epoch）；④ 本小時 M1 只送最近 M1_LIVE_MAX 根。
#   reason 改短標籤（最多 REASON_MAX_CHARS 個字；0＝叫 Opus 留空），日誌行由 Python 按 action／價／SL／TP／信心組出（輸出 265 → 約 40 tok）。
M1_LIVE_MAX = _i("XAU_M1_LIVE_MAX", 30)                     # 本小時 M1 最多送幾根（0＝全部）
RECENT_DECISIONS = _i("XAU_RECENT_DECISIONS", 3)            # 即時段帶幾條最近決策
REASON_MAX_CHARS = _i("XAU_REASON_MAX_CHARS", 20)           # Opus reason 標籤上限；0＝留空。退回舊行為：XAU_REASON_MAX_CHARS=200
# F：空倉、上次係 HOLD、價格變動 < REUSE_ATR_MULT × M1 ATR、冇新 M15 收盤 → 沿用 HOLD（最多連續 REUSE_MAX_MIN 分鐘）
#    off｜shadow（預設：只記錄「會沿用」唔慳錢，驗證一日）｜on
REUSE_HOLD = _s("XAU_REUSE_HOLD", "shadow").lower()
REUSE_ATR_MULT = _f("XAU_REUSE_ATR_MULT", 0.3)
REUSE_MAX_MIN = _i("XAU_REUSE_MAX_MIN", 5)
# D：空倉時只喺呢段 UTC 鐘數問 Claude（例 "07-17" = 07:00–16:59 UTC；空＝全日）；有倉照管
ACTIVE_HOURS_UTC = _s("XAU_ACTIVE_HOURS_UTC", "")
# H（使用者 10-23 揀「穩陣＋H」）：有倉時程式按教學第 1／4 條移止損（hold_rules.py）；off｜shadow（預設：只記錄唔改行為）｜on
#    on 時 Opus 只喺新 M15／首次 1R／價格離 SL 或 TP ≤0.5×ATR／每 HOLD_RULES_ASK_MIN 分鐘先問；止損只准收緊、唔收到 0.5×ATR 內
HOLD_RULES = _s("XAU_HOLD_RULES", "shadow").lower()
# S（使用者 10-23「開 S shadow」）：空倉時規則前篩（prescreen.py），off｜shadow（預設：照問，只記錄）｜on（唔問，cost 0）
#    問 Opus 條件：新 M15／價格離上次問 Opus ≥ ATR_MULT×M1 ATR／貼近擺動點或前日高低亞洲高低 ≤ NEAR／前 15 分鐘走 ≥ MOVE15
PRESCREEN = _s("XAU_PRESCREEN", "shadow").lower()
PRESCREEN_ATR_MULT = _f("XAU_PRESCREEN_ATR_MULT", 0.3)
PRESCREEN_NEAR = _f("XAU_PRESCREEN_NEAR", 2.0 if PRODUCT["digits"] == 2 else 0.0005)
PRESCREEN_MOVE15 = _f("XAU_PRESCREEN_MOVE15", 3.0 if PRODUCT["digits"] == 2 else 0.0010)
HOLD_RULES_ASK_MIN = _i("XAU_HOLD_RULES_ASK_MIN", 5)
HOLD_RULES_TOL = _f("XAU_HOLD_RULES_TOL", 1.0 if PRODUCT["digits"] == 2 else 0.0010)   # shadow 統計：規則 vs Opus 止損「相差 ≤tol」
# [R369] 921 反向真倉（IDEAS #225；使用者 11-03 喺總指揮「根據921做一個完全相反嘅策略，用真倉；921照舊影子測試；不要影響921決策」）。預設關。
#   921 影子（XAU_EXECUTE=0）每次紙上開倉 → 反向用新 magic 落相反方向：SL＝921 TP、TP＝921 SL（伺服器端即掛）；921 紙上平倉（止蝕／止賺／AI 平倉／最長持倉／日蝕）→ 反向同時平。
#   921 移止損唔跟（反向 TP 固定喺 921 原 SL；921 平倉時反向市價平，最多遲 1 分鐘）。只喺主服務（唔係訊號書）。921 決策流程一啲都唔改（只係事後寫事件）。
REVERSE_LIVE = _b("XAU_REVERSE_LIVE", False)
REVERSE_MAGIC = _i("XAU_REVERSE_MAGIC", MAGIC + 5 if not SIGNAL_BOOK else 0)   # 921 → 926（唔撞 921–925、931–935）
REVERSE_ACCOUNT = _s("XAU_REVERSE_ACCOUNT", "") or ACCOUNT                     # 預設同 921（…63）
REVERSE_LOTS = _f("XAU_REVERSE_LOTS", 0.01)                                    # 按風險關（XAU_RISK_SIZING=0）或權益讀唔到時嘅固定手數
REVERSE_RISK_PCT = _f("XAU_REVERSE_RISK_PCT", RISK_PCT)                        # 使用者 11-03 喺總指揮：同 921 一樣按風險 2%（zhuge-xau XAU_RISK_PCT=2）；風險用反向止蝕（＝921 TP）距離計
REVERSE_MAX_LOTS = _f("XAU_REVERSE_MAX_LOTS", MAX_LOTS)                        # 硬上限（使用者：同 921 一樣 0.10 手）
REVERSE_DAY_STOP_HKD = _f("XAU_REVERSE_DAY_STOP_HKD", 2000.0)                  # 926 當日蝕到呢個數停開新倉；0＝唔設
REVERSE_SIGNAL_TTL_SEC = _i("XAU_REVERSE_SIGNAL_TTL_SEC", 180)                 # 921 開倉事件幾耐內先跟（遲咗唔追）
# [IDEAS #1125] 趨勢突破真倉簿（使用者 11-08「兩個戶口一個做一類」「…63 戶口做趨勢寫一本新嘅簿，跟 10 月尾 signal」→ 揀「補入 10-30 嗰張空單」）。預設關。
#   規則：#1107 上季高／低突破（SL 上季中位、季尾平）＋#1113 低波幅 20 日突破（SL 20 日中位、10 個交易日平）；EA 用 magic 927 掛一張 …63 圖。
#   一次一張（EA close 係按 magic 全平）；固定手數；SL 伺服器端即掛、冇 TP。只喺主服務（唔係訊號書）。
TREND_LIVE = _b("XAU_TREND_LIVE", False)
TREND_MAGIC = _i("XAU_TREND_MAGIC", MAGIC + 6 if not SIGNAL_BOOK else 0)       # 921 → 927
TREND_ACCOUNT = _s("XAU_TREND_ACCOUNT", "") or ACCOUNT                         # 預設同 921（…63）
TREND_LOTS = _f("XAU_TREND_LOTS", 0.01)
TREND_MAX_LOTS = _f("XAU_TREND_MAX_LOTS", 0.01)
# [11-12 使用者「利用複式策略」] 複利手數（預設關）：新開倉時 手數＝floor(戶口權益 ÷ 每 0.01 手所需權益) × 0.01，最少 TREND_LOTS、最多 TREND_COMPOUND_MAX_LOTS；
#   「每 0.01 手所需權益」＝呢個戶口全部趨勢簿 0.01 手時嘅歷史最大回落 × 1.5（HKD，要逐個戶口設定）；持倉中唔加減；冇權益數就用返 TREND_LOTS。
TREND_COMPOUND = _b("XAU_TREND_COMPOUND", False)
TREND_COMPOUND_UNIT_HKD = _f("XAU_TREND_COMPOUND_UNIT_HKD", 0.0)
TREND_COMPOUND_MAX_LOTS = _f("XAU_TREND_COMPOUND_MAX_LOTS", 0.05)
# [11-12 使用者「贏的時候加注、輸的時候不加注、每次注碼一樣」] ratchet（預設）＝手數跟戶口結餘「最高水位」，只升唔跌；sym＝跟而家權益，跌會減。
TREND_COMPOUND_MODE = _s("XAU_TREND_COMPOUND_MODE", "ratchet").strip().lower()
TREND_FIXED_MAGICS = tuple(int(x) for x in _s("XAU_TREND_FIXED_MAGICS", "").replace(" ", "").split(",") if x.isdigit())   # [11-13 使用者「63 0.01」] 呢啲 magic 嘅簿唔跟複利，永遠用固定手數（例 944）


def _lots_by_magic(raw):
    """「949:0.05,944:0.01」→ {949: 0.05, 944: 0.01}；格式唔啱、≤0 或者 > 0.10 嘅項目略過（EA 黃金單張上限 0.10）。"""
    out = {}
    for item in str(raw or "").replace(" ", "").split(","):
        mg, _, v = item.partition(":")
        try:
            lot = round(float(v), 2)
        except ValueError:
            continue
        if mg.isdigit() and 0 < lot <= 0.10:
            out[int(mg)] = lot
    return out


# [11-20 使用者喺總指揮揀「(a) 改用 0.05 手」，只限 949] 逐個 magic 固定手數：有設就用呢個（唔跟複利、唔受 TREND_LOTS／TREND_MAX_LOTS 影響），其他簿照舊。
TREND_LOTS_BY_MAGIC = _lots_by_magic(_s("XAU_TREND_LOTS_BY_MAGIC", ""))
TREND_ADDON = {int(k): float(v) for k, _, v in (x.partition(":") for x in _s("XAU_TREND_ADDON", "").replace(" ", "").split(",")) if k.isdigit() and v.replace(".", "", 1).isdigit() and float(v) > 0}   # [IDEAS #1312／#11112，使用者 11-18「改942」] 「magic:倍數」，例 942:1＝D1 規則主倉收市賺 ≥ 1×訊號日 ATR14 就加一張（只加一次）；預設冇（唔加）
TREND_LONG_ONLY = _b("XAU_TREND_LONG_ONLY", False)                              # [IDEAS #1442] D1 收市規則只做多（白銀）；預設雙向（黃金唔變）
TREND_MIN_SL_ABS = _f("XAU_TREND_MIN_SL_ABS", 3.0 if PRODUCT["kind"] == "gold" else 0.0)   # D1 收市規則最低止蝕（價格單位）：黃金 3 美元；其他產品只用 0.3×ATR
TREND_DROP_SUNDAY = _b("XAU_TREND_DROP_SUNDAY", PRODUCT["kind"] != "gold")       # [IDEAS #1442] 日線唔收星期日 K 線（黃金預設照舊收 21:00 UTC 後）
# [IDEAS #1463] 月尾股債再平衡（merebal）：交易日曆（US／UK）、Yahoo 指數代號、入／出場 UTC 時間、保險止蝕（回測入面持倉期收市計最深 −5.6%，冇掂過 10%）
TREND_MEREBAL_CAL = _s("XAU_TREND_MEREBAL_CAL", "US").upper()
TREND_MEREBAL_IDX = _s("XAU_TREND_MEREBAL_IDX", "^GSPC")
TREND_MEREBAL_UTC_MIN = _i("XAU_TREND_MEREBAL_UTC_MIN", 20 * 60 + 45)
TREND_MEREBAL_SL_PCT = _f("XAU_TREND_MEREBAL_SL_PCT", 10.0)
# [IDEAS #1697，使用者 11-15「新 NISA 上真倉」「自動落單，0.01 手」] 規則 nisafix：每月第 2 個日本營業日東京 09:00 做多、09:53 後平（分鐘以東京時間計）
TREND_NISAFIX_ENTER_MIN = _i("XAU_TREND_NISAFIX_ENTER_MIN", 9 * 60)
TREND_NISAFIX_WINDOW = _i("XAU_TREND_NISAFIX_WINDOW", 10)
TREND_NISAFIX_EXIT_MIN = _i("XAU_TREND_NISAFIX_EXIT_MIN", 9 * 60 + 53)
TREND_NISAFIX_SL_PCT = _f("XAU_TREND_NISAFIX_SL_PCT", 0.4)
# [IDEAS #1638／#1738，使用者 11-17「用 CFD，4 手，自動落單，蝕 10% 就停」] 規則 hkhol：內地休市前最後一個香港交易日收市前入、最後休市日收市前平
TREND_HKHOL_LEAD_MIN = _i("XAU_TREND_HKHOL_LEAD_MIN", 10)       # 收市前幾多分鐘入／出（15:50；半日市 11:50）
TREND_HKHOL_SL_PCT = _f("XAU_TREND_HKHOL_SL_PCT", 8.0)          # 保險止蝕（伺服器端）；歷史最差一段 −7.7%
TREND_HKHOL_STOP_PCT = _f("XAU_TREND_HKHOL_STOP_PCT", 10.0)     # 累計淨蝕 ≥ 名義值呢個百分比 → 唔再開（返影子）
TREND_HKHOL_MAX_SEG = _i("XAU_TREND_HKHOL_MAX_SEG", 8)          # 做滿呢個段數而累計 ≤ 0 → 唔再開
TREND_RULES = tuple(x.strip() for x in _s("XAU_TREND_RULES", "qbrk,lvbrk").split(",") if x.strip())
TREND_ADOPT = tuple(x.strip() for x in _s("XAU_TREND_ADOPT", "").split(",") if x.strip())   # 例 qbrk：本季已觸發而未止蝕嘅單，開咗之後用現價補入一次
TREND_DAY_STOP_HKD = _f("XAU_TREND_DAY_STOP_HKD", 2000.0)
TREND_BOOKS = tuple(x.strip() for x in _s("XAU_TREND_BOOKS", "").split(",") if x.strip())   # [11-10] 額外趨勢簿「magic:規則[+規則]」，例 937:spike,938:wide；狀態 <PREFIX>trend/<magic>/
TREND_EXIT_UTC_MIN = _i("XAU_TREND_EXIT_UTC_MIN", 20 * 60 + 45)               # 到期日 UTC 20:45 之後平（回測用當日最後一根收市）
