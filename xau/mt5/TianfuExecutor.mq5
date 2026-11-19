//+------------------------------------------------------------------+
//| 🌌 天覆陣執行器 TianfuExecutor.mq5  v0.3（2026-10-20，未編譯、未測）   |
//| v0.3：心跳加 account（登入號）／server／realized_total（自 InpLedgerStart）|
//| v0.38（10-23）：cmd_ack 加 account（權杖公開，服務核對 XAU_ACCOUNT 先認回報）|
//| v0.39（10-28）：open 指令可帶 note=…，寫入 MT5 註解（AI決策／跟單CTC）        |
//| v0.40（10-28）：註解超 31 字先截 note、保留完整 id（服務端同時改 JSON 唔轉義）|
//| v0.41（10-30）：open 指令帶 px=決策價｜dev=上限 → 不利偏離 > dev 唔開（#145 P3）|
//| v0.42（11-18）：open 指令帶 add=1 → 准喺剛好一張同方向自己倉上加第二張（942 #1312）|
//| v0.43（11-18）：網址按 magic／商品自動（全部現行服務）；magic 按商品自動補齊；戶口總階梯 magic 內建完整清單（InpBotMagics 只係額外加）|
//| v0.46（11-20）：戶口總階梯內建 magic 清單加 950（#1113 lvbrk，…69）；其他同 v0.45。                 |
//| v0.45（11-20）：戶口總階梯內建 magic 清單加 949（#1113 lvbrk，…63）；其他同 v0.44。                 |
//| v0.44（11-18）：零設定（使用者「所有嘢都係 EA 裏面 set 好晒」）：開機向本商品候選服務 discover 攞呢個戶口嘅 magic，|
//|       每張圖用終端全域變數鎖搶一本（TIANFU_LOCK_<magic>），一本一張圖、唔會兩張搶；先搶 live（真倉）後搶 feed；冇圖負責嘅 live 即刻 Telegram。|
//|       刪晒輸入（權杖內建、網址／magic 自動）；淨係留 demo 用 InpTestUrl。落唔落單由服務控制；緊急掣：F3 設 TIANFU_HALT=1。|
//|       服務用 XAU_ACCOUNT 分辨 demo／真戶口，只向該登入號發指令。          |
//|                                                                  |
//| （舊）影子階段 InpDryRun 資料源用法：v0.44 起取消——影子簿由服務控制（唔出指令），EA 唔再有 dry-run。|
//|                                                                  |
//| 純執行器：唔自己決策。每 60 秒向 zhuge-xau 送心跳，執行回應入面        |
//| cmd_text 嘅指令（open／close／modify），回報 cmd_ack。               |
//|                                                                  |
//| 設計原則（來自 V23 踩過嘅坑，見 handoff/天覆陣.md §3）：               |
//|  · 只管 _Symbol ＋ magic 嘅倉（v0.36 按圖表商品自動）；唔平其他 magic   |
//|  · 回報嘅盈虧只計自己 magic（已實現今日＋浮動），唔用戶口淨值           |
//|  · 開倉一定帶伺服器端 SL（冇 SL 嘅 open 指令拒絕執行）                 |
//|  · cmd id 去重：用 GlobalVariable 記最近執行過嘅 id，重啟都唔重複      |
//|  · 唔做定時出場、唔做帳戶回撤熔斷（呢啲由 Cloud Run 決定）             |
//|  · 日誌唔印權杖同網址                                              |
//| 用法：MT5 → 工具 → 選項 → EA 交易 → 允許 WebRequest 加服務網址；    |
//|       （v0.44 起權杖內建，唔使填）                                  |
//+------------------------------------------------------------------+
#property copyright "zhuge / 天覆陣"
#property version   "0.44"
#property strict
#include <Trade\Trade.mqh>

#define EA_TOKEN       "123456"          // v0.44：WEBHOOK_SECRET_TOKEN 內建（11-18 核對 8 個服務用緊嘅都係呢個公開預設值；使用者「權杖用返而家嘅、唔需要再輸入」）
input string InpTestUrl    = "";        // 只係 demo／排錯：填咗就只向呢個網址 discover（新名，舊圖嘅舊輸入唔會蓋到）

// v0.44：以前嘅輸入全部變常數（MT5 重新編譯後舊圖保存嘅 InpUrl／InpMagic／InpBotMagics／InpDryRun 自然失效）
#define INTERVAL_SEC    60
#define TIMEOUT_MS      8000
#define SLIPPAGE_PTS    50
#define LEDGER_START    "2026.10.20"
#define LOCK_STALE_SEC  180
#define HALT_GV         "TIANFU_HALT"

CTrade   trade;
long     g_magic = 0;                    // v0.36：實際用嘅 magic（InpMagic 或按 _Symbol 自動）
string   g_url   = "";                   // v0.36：實際用嘅網址（InpUrl 或按 _Symbol 自動）

//---------------------------------------------------------------- v0.36 EA 參數跟圖表預設（使用者 10-21）
// v0.43：天覆陣全部 magic（戶口總階梯合計用；加新簿要喺度加，同 xau/mt5/README.md 一致）
#define BOT_MAGICS "921,922,923,924,925,926,927,931,932,933,934,935,936,937,938,939,940,941,942,943,944,945,946,947,948,949,950"
#define URL_TAIL   "-1056099871997.europe-west1.run.app/"

string SymU()                                                 // 商品名大寫（後綴如 .r／.cash／#前綴照留，用「包含」比對）
{
   string s = _Symbol; StringToUpper(s); return s;
}
bool SymHas(string key) { return StringFind(SymU(), key) >= 0; }
string Svc(string name) { return "https://" + name + URL_TAIL; }

// v0.44：本商品嘅候選服務（discover 用）；服務按自己 env 判戶口，回呢個戶口喺佢度有邊啲 magic
int Candidates(string &out[])
{
   ArrayResize(out, 0);
   if(InpTestUrl != "") { ArrayResize(out, 1); out[0] = InpTestUrl; }
   else if(SymHas("XAUUSD") || SymHas("GOLD")) { ArrayResize(out, 2); out[0] = Svc("zhuge-xau"); out[1] = Svc("zhuge-xau-sig"); }
   else if(SymHas("XAGUSD") || SymHas("SILVER")) { ArrayResize(out, 1); out[0] = Svc("zhuge-xag"); }
   else if(SymHas("EURUSD")) { ArrayResize(out, 1); out[0] = Svc("zhuge-eurusd"); }
   else if(SymHas("USDJPY")) { ArrayResize(out, 1); out[0] = Svc("zhuge-usdjpy"); }
   else if(SymHas("SP500") || SymHas("US500") || SymHas("SPX")) { ArrayResize(out, 1); out[0] = Svc("zhuge-sp500"); }
   else if(SymHas("UK100") || SymHas("FTSE")) { ArrayResize(out, 1); out[0] = Svc("zhuge-uk100"); }
   else if(SymHas("HK50") || SymHas("HSI")) { ArrayResize(out, 1); out[0] = Svc("zhuge-hk50"); }
   for(int i = 0; i < ArraySize(out); i++) if(StringSubstr(out[i], StringLen(out[i]) - 1) != "/") out[i] += "/";
   return ArraySize(out);
}

double MaxLots()                                               // v0.44：按商品嘅單張上限（第二道鎖；服務有自己上限）
{
   if(SymHas("HK50") || SymHas("HSI")) return 4.0;
   if(SymHas("USDJPY")) return 1.0;
   if(SymHas("SP500") || SymHas("US500") || SymHas("SPX") || SymHas("UK100") || SymHas("FTSE")) return 0.5;
   if(SymHas("XAGUSD") || SymHas("SILVER")) return 0.05;
   return 0.10;
}

//---------------------------------------------------------------- v0.44 搵簿＋鎖
long     g_disc_m[];                     // discover 返嚟嘅 magic（live 喺前、feed 喺後）
string   g_disc_u[];                     // 對應服務網址
bool     g_disc_l[];                     // true＝live（真倉／有落單權）；false＝feed（只送數據）
datetime g_last_disc = 0;
double   g_me = 0;                       // 呢個 EA 實例嘅鎖 id
datetime g_last_idle_msg = 0;
datetime g_start = 0;                    // 啟動時間：頭 3 分鐘唔報 unclaimed（升級時各圖仲搶緊）
bool     g_need_hist = true;             // 首個心跳回填 M1／M15 歷史；之後服務回 need_history:true 再送
string   g_seen_ids = "";                // 最近執行過嘅 id，以 | 分隔
string LockName(long m) { return "TIANFU_LOCK_" + IntegerToString(m); }
string LockTime(long m) { return "TIANFU_LOCKT_" + IntegerToString(m); }
string PrefName()       { return "TIANFU_CHART_" + IntegerToString(ChartID()); }
double Gv(string n)     { return GlobalVariableCheck(n) ? GlobalVariableGet(n) : 0.0; }
void   Touch(long m)    { if(!GlobalVariableCheck(LockTime(m))) GlobalVariableTemp(LockTime(m)); GlobalVariableSet(LockTime(m), (double)TimeLocal()); }
bool   Fresh(long m)    { return Gv(LockName(m)) != 0 && (double)TimeLocal() - Gv(LockTime(m)) <= LOCK_STALE_SEC; }
bool   Mine(long m)     { return m > 0 && Gv(LockName(m)) == g_me; }
bool   Halted()         { return Gv(HALT_GV) > 0; }

bool Post(string url, string body, string &reply);
string JsonEsc(string s);
void LoadSeen();

bool TryClaim(long m)
{
   string nm = LockName(m);
   if(!GlobalVariableCheck(nm)) GlobalVariableTemp(nm);        // 臨時變數：終端關咗自動消失；新建值＝0
   double cur = GlobalVariableGet(nm);
   if(cur == g_me) { Touch(m); return true; }
   if(cur != 0 && Fresh(m)) return false;                      // 有人負責緊
   if(!GlobalVariableSetOnCondition(nm, g_me, cur)) return false;   // 原子：同一刻兩張圖只有一張成功
   Touch(m);
   return true;
}

void Release()
{
   if(g_magic > 0 && Mine(g_magic)) GlobalVariableSetOnCondition(LockName(g_magic), 0, g_me);
}

string UrlFor(long m)
{
   for(int i = 0; i < ArraySize(g_disc_m); i++) if(g_disc_m[i] == m) return g_disc_u[i];
   return "";
}

bool IsLive(long m)
{
   for(int i = 0; i < ArraySize(g_disc_m); i++) if(g_disc_m[i] == m) return g_disc_l[i];
   return false;
}

bool HasOwnPos(long m)                                         // 本圖商品有冇呢個 magic 嘅倉（升級第一分鐘優先搶返有倉嗰本）
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) == _Symbol && PositionGetInteger(POSITION_MAGIC) == m) return true;
   }
   return false;
}

string UnclaimedOf(bool live)                                  // 冇新鮮鎖嘅簿（頭 3 分鐘唔報：升級時各圖仲搶緊）
{
   string u = "";
   if(TimeLocal() - g_start < LOCK_STALE_SEC) return u;
   for(int i = 0; i < ArraySize(g_disc_m); i++)
      if(g_disc_l[i] == live && !Fresh(g_disc_m[i])) u += (u == "" ? "" : ",") + IntegerToString(g_disc_m[i]);
   return u;
}

int ParseList(string reply, string key, long &out[])           // "key":"1,2,3" → out；冇呢個 key → -1
{
   ArrayResize(out, 0);
   string tag = "\"" + key + "\":\"";
   int a = StringFind(reply, tag);
   if(a < 0) return -1;
   a += StringLen(tag);
   int e = StringFind(reply, "\"", a);
   if(e < 0) return -1;
   string parts[]; int n = StringSplit(StringSubstr(reply, a, e - a), ',', parts);
   for(int i = 0; i < n; i++)
   {
      long m = (long)StringToInteger(parts[i]);
      if(m > 0) { int z = ArraySize(out); ArrayResize(out, z + 1); out[z] = m; }
   }
   return ArraySize(out);
}

void AddDisc(long &ms[], string &us[], bool &ls[], long m, string u, bool live)
{
   for(int i = 0; i < ArraySize(ms); i++) if(ms[i] == m) { if(live) ls[i] = true; return; }   // 兩個服務都報同一個 magic：取一次
   int z = ArraySize(ms); ArrayResize(ms, z + 1); ArrayResize(us, z + 1); ArrayResize(ls, z + 1);
   ms[z] = m; us[z] = u; ls[z] = live;
}

void Discover()
{
   string c[]; int nc = Candidates(c);
   long ms[]; string us[]; bool ls[];
   string ul = UnclaimedOf(true), uf = UnclaimedOf(false);    // 用上一輪清單計；服務只認自己清單入面嘅 magic，live 即刻 Telegram
   for(int k = 0; k < nc; k++)
   {
      string body = StringFormat("{\"action\":\"discover\",\"token\":\"%s\",\"account\":\"%I64d\",\"server\":\"%s\",\"symbol\":\"%s\",\"ea\":\"TianfuExecutor/0.46\",\"unclaimed_live\":\"%s\",\"unclaimed_feed\":\"%s\"}",
                                 JsonEsc(EA_TOKEN), (long)AccountInfoInteger(ACCOUNT_LOGIN), JsonEsc(AccountInfoString(ACCOUNT_SERVER)), _Symbol, ul, uf);
      string reply;
      long lv[], fd[], al[];
      bool ok = Post(c[k], body, reply) && StringFind(reply, "\"status\":\"ok\"") >= 0;
      int nl = ok ? ParseList(reply, "live", lv) : -1;
      int nf = ok ? ParseList(reply, "feed", fd) : -1;
      if(ok && nl < 0 && ParseList(reply, "magics", al) >= 0)  // 舊版服務（冇 live／feed）：全部當 live（寧願多搶）
      {
         for(int i = 0; i < ArraySize(al); i++) AddDisc(ms, us, ls, al[i], c[k], true);
         continue;
      }
      if(!ok || nl < 0 || nf < 0)                              // 呢個服務今次失敗：沿用佢上次成功嘅清單（唔影響其他服務；總指揮 #1081 🟠3）
      {
         for(int i = 0; i < ArraySize(g_disc_m); i++)
            if(g_disc_u[i] == c[k]) AddDisc(ms, us, ls, g_disc_m[i], g_disc_u[i], g_disc_l[i]);
         continue;
      }
      for(int i = 0; i < nl; i++) AddDisc(ms, us, ls, lv[i], c[k], true);
      for(int i = 0; i < nf; i++) AddDisc(ms, us, ls, fd[i], c[k], false);
   }
   g_last_disc = TimeLocal();
   int n = ArraySize(ms), z = 0;                               // 排好：live 喺前、feed 喺後（各自保持服務回嘅次序）
   ArrayResize(g_disc_m, n); ArrayResize(g_disc_u, n); ArrayResize(g_disc_l, n);
   for(int pass = 0; pass < 2; pass++)
      for(int i = 0; i < n; i++)
         if(ls[i] == (pass == 0)) { g_disc_m[z] = ms[i]; g_disc_u[z] = us[i]; g_disc_l[z] = ls[i]; z++; }
}

void SetMagic(long m)
{
   g_magic = m; g_url = UrlFor(m); g_need_hist = true; g_seen_ids = "";
   if(m > 0) { LoadSeen(); GlobalVariableSet(PrefName(), (double)m); }
   PrintFormat("🔧 v0.46 負責 magic=%I64d（%s）url=%s", g_magic, m > 0 ? (IsLive(m) ? "真倉簿" : "資料源簿") : "閒置", g_url);
}

long PickFree(bool live, bool need_pos)                        // 搵一本冇新鮮鎖、搶到嘅簿
{
   for(int i = 0; i < ArraySize(g_disc_m); i++)
   {
      long m = g_disc_m[i];
      if(g_disc_l[i] != live || m == g_magic) continue;
      if(need_pos && !HasOwnPos(m)) continue;
      if(Fresh(m) && !Mine(m)) continue;
      if(TryClaim(m)) return m;
   }
   return 0;
}

// 搶簿次序（總指揮 11-18 審 #1081）：
//   ① 呢張圖上次負責、而鎖仲係自己（重新編譯唔換簿）
//   ② live 而本商品有自己倉、冇新鮮鎖 → ③ 其他 live → ④ 上次負責嘅 feed → ⑤ feed 有倉 → ⑥ 其他 feed
//   負責緊 feed 而有 live 冇人負責 → 先搶到 live 先放低 feed（真倉一定有圖管）
void EnsureClaim()
{
   if(g_magic > 0 && Mine(g_magic) && UrlFor(g_magic) != "")
   {
      Touch(g_magic);
      if(IsLive(g_magic)) return;
      long up = PickFree(true, true);
      if(up == 0) up = PickFree(true, false);
      if(up > 0)
      {
         PrintFormat("⬆️ 真倉簿 %I64d 冇圖負責：放低資料源簿 %I64d、轉做 %I64d", up, g_magic, up);
         Release(); SetMagic(up);
      }
      return;
   }
   if(g_magic > 0) { Release(); SetMagic(0); }
   long pref = (long)Gv(PrefName());
   if(pref > 0 && UrlFor(pref) != "" && Mine(pref) && TryClaim(pref)) { SetMagic(pref); return; }
   long m = PickFree(true, true);
   if(m == 0) m = PickFree(true, false);
   if(m == 0 && pref > 0 && UrlFor(pref) != "" && !IsLive(pref) && TryClaim(pref)) m = pref;
   if(m == 0) m = PickFree(false, true);
   if(m == 0) m = PickFree(false, false);
   if(m > 0) SetMagic(m);
}

datetime g_last_m1 = 0;
#define  SEEN_GV   "TIANFU_SEEN_IDS_"
#define  MAX_SEEN  40

//---------------------------------------------------------------- 工具
string P(double x) { return DoubleToString(x, _Digits); }   // v0.34：價格按商品小數位（XAUUSD 2、EURUSD 5），唔再寫死 %.2f
string JsonEsc(string s) { StringReplace(s, "\\", "\\\\"); StringReplace(s, "\"", "\\\""); return s; }

bool IsMine(ulong ticket)
{
   if(!PositionSelectByTicket(ticket)) return false;
   if(PositionGetString(POSITION_SYMBOL) != _Symbol) return false;
   return PositionGetInteger(POSITION_MAGIC) == g_magic;
}

// v0.37：同一商品可以有兩張圖表（921 主服務＋931 訊號書），去重檔要按 magic 分開
string SeenFile() { return "tianfu_seen_" + _Symbol + "_" + IntegerToString(g_magic) + ".txt"; }

void LoadSeen()
{
   string gv = SEEN_GV + _Symbol;
   // GlobalVariable 只存 double，所以 id 清單用 chart 物件唔穩陣；改用檔案
   int h = FileOpen(SeenFile(), FILE_READ | FILE_TXT | FILE_ANSI);
   if(h != INVALID_HANDLE) { g_seen_ids = FileReadString(h); FileClose(h); }
}

void SaveSeen()
{
   int h = FileOpen(SeenFile(), FILE_WRITE | FILE_TXT | FILE_ANSI);
   if(h != INVALID_HANDLE) { FileWriteString(h, g_seen_ids); FileClose(h); }
}

bool Seen(string id) { return StringFind("|" + g_seen_ids + "|", "|" + id + "|") >= 0; }

void MarkSeen(string id)
{
   string parts[];
   int n = StringSplit(g_seen_ids, '|', parts);
   string out = id;
   int kept = 0;
   for(int i = 0; i < n && kept < MAX_SEEN - 1; i++)
      if(parts[i] != "" && parts[i] != id) { out += "|" + parts[i]; kept++; }
   g_seen_ids = out;
   SaveSeen();
}

// 自己 magic 嘅已實現盈虧（含佣金、隔夜利息），由 from 起
double OwnRealizedSince(datetime from)
{
   if(!HistorySelect(from, TimeCurrent())) return 0.0;
   double sum = 0.0;
   for(int i = HistoryDealsTotal() - 1; i >= 0; i--)
   {
      ulong d = HistoryDealGetTicket(i);
      if(d == 0) continue;
      if(HistoryDealGetString(d, DEAL_SYMBOL) != _Symbol) continue;
      if(HistoryDealGetInteger(d, DEAL_MAGIC) != g_magic) continue;
      if(HistoryDealGetInteger(d, DEAL_ENTRY) == DEAL_ENTRY_IN) continue;
      sum += HistoryDealGetDouble(d, DEAL_PROFIT) + HistoryDealGetDouble(d, DEAL_COMMISSION) + HistoryDealGetDouble(d, DEAL_SWAP);
   }
   return sum;
}

double OwnRealizedToday() { return OwnRealizedSince((datetime)(TimeCurrent() - TimeCurrent() % 86400)); }

// v0.35 戶口總階梯：天覆陣全部產品（InpBotMagics）嘅合計，任何商品
bool IsBotMagic(long magic)
{
   string parts[];
   int n = StringSplit(BOT_MAGICS, ',', parts);                 // v0.44：只用內建清單
   for(int i = 0; i < n; i++) { string t = parts[i]; StringTrimLeft(t); StringTrimRight(t); if(t != "" && StringToInteger(t) == magic) return true; }
   return false;
}
double BotsRealizedSince(datetime from)
{
   if(!HistorySelect(from, TimeCurrent())) return 0.0;
   double sum = 0.0;
   for(int i = HistoryDealsTotal() - 1; i >= 0; i--)
   {
      ulong d = HistoryDealGetTicket(i);
      if(d == 0) continue;
      if(!IsBotMagic(HistoryDealGetInteger(d, DEAL_MAGIC))) continue;
      if(HistoryDealGetInteger(d, DEAL_ENTRY) == DEAL_ENTRY_IN) continue;
      sum += HistoryDealGetDouble(d, DEAL_PROFIT) + HistoryDealGetDouble(d, DEAL_COMMISSION) + HistoryDealGetDouble(d, DEAL_SWAP);
   }
   return sum;
}
double BotsRealizedToday() { return BotsRealizedSince((datetime)(TimeCurrent() - TimeCurrent() % 86400)); }
double BotsRealizedTotal() { return BotsRealizedSince(StringToTime(LEDGER_START)); }
double BotsFloating()
{
   double f = 0.0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0 || !PositionSelectByTicket(t)) continue;
      if(!IsBotMagic(PositionGetInteger(POSITION_MAGIC))) continue;
      f += PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
   }
   return f;
}
double OwnRealizedTotal() { return OwnRealizedSince(StringToTime(LEDGER_START)); }

//---------------------------------------------------------------- 自動交易三個開關（終端掣／EA 屬性／戶口）
bool TerminalAT() { return (bool)TerminalInfoInteger(TERMINAL_TRADE_ALLOWED); }
bool EaAT()       { return (bool)MQLInfoInteger(MQL_TRADE_ALLOWED); }
bool AccountAT()  { return (bool)AccountInfoInteger(ACCOUNT_TRADE_EXPERT) && (bool)AccountInfoInteger(ACCOUNT_TRADE_ALLOWED); }
string TradeAllowedJson()
{
   return StringFormat("{\"terminal\":%s,\"ea\":%s,\"account\":%s}",
                       TerminalAT() ? "true" : "false", EaAT() ? "true" : "false", AccountAT() ? "true" : "false");
}
string TradeBlockedReason()      // "" = 三個都開
{
   string r = "";
   if(!TerminalAT()) r += "terminal Algo Trading off;";
   if(!EaAT())       r += "EA property Allow Algo Trading off;";
   if(!AccountAT())  r += "account trading not allowed;";
   return r;
}

//---------------------------------------------------------------- 歷史回填（v0.33）：330 根 M1＋60 根 M15，服務合併後即刻夠 20 根 M15
string BuildHist()
{
   MqlRates r1[], r15[];
   ArraySetAsSeries(r1, true); ArraySetAsSeries(r15, true);
   string s1 = "", s15 = "";
   int n1 = CopyRates(_Symbol, PERIOD_M1, 1, 330, r1);
   for(int i = n1 - 1; i >= 0; i--)
   {
      if(s1 != "") s1 += ",";
      s1 += StringFormat("[%I64d,%s,%s,%s,%s]", (long)r1[i].time, P(r1[i].open), P(r1[i].high), P(r1[i].low), P(r1[i].close));
   }
   int n15 = CopyRates(_Symbol, PERIOD_M15, 1, 60, r15);
   for(int i = n15 - 1; i >= 0; i--)
   {
      if(s15 != "") s15 += ",";
      s15 += StringFormat("[%I64d,%s,%s,%s,%s]", (long)r15[i].time, P(r15[i].open), P(r15[i].high), P(r15[i].low), P(r15[i].close));
   }
   PrintFormat("📚 回填歷史：M1 %d 根、M15 %d 根", n1, n15);
   return StringFormat(",\"m1_hist\":[%s],\"m15_hist\":[%s]", s1, s15);
}

//---------------------------------------------------------------- 心跳封包
string BuildHeartbeat()
{
   double buy = 0, sell = 0, floating = 0;
   string pos_json = "";
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0 || !IsMine(t)) continue;
      double v = PositionGetDouble(POSITION_VOLUME);
      long type = PositionGetInteger(POSITION_TYPE);
      if(type == POSITION_TYPE_BUY) buy += v; else sell += v;
      floating += PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
      if(pos_json != "") pos_json += ",";
      pos_json += StringFormat("{\"ticket\":%I64u,\"side\":\"%s\",\"lots\":%.2f,\"entry\":%s,\"sl\":%s,\"tp\":%s,\"open_time\":%I64d}",
                               t, type == POSITION_TYPE_BUY ? "BUY" : "SELL", v, P(PositionGetDouble(POSITION_PRICE_OPEN)),
                               P(PositionGetDouble(POSITION_SL)), P(PositionGetDouble(POSITION_TP)), (long)PositionGetInteger(POSITION_TIME));
   }
   MqlRates r1[], r15[];
   ArraySetAsSeries(r1, true); ArraySetAsSeries(r15, true);
   string m1 = "null", m15 = "null";
   if(CopyRates(_Symbol, PERIOD_M1, 1, 1, r1) > 0)
   {
      bool is_new = (r1[0].time != g_last_m1);
      if(is_new) g_last_m1 = r1[0].time;
      m1 = StringFormat("{\"symbol\":\"%s\",\"time\":%I64d,\"open\":%s,\"high\":%s,\"low\":%s,\"close\":%s,\"volume\":%I64d,\"is_new_bar\":%s}",
                        _Symbol, (long)r1[0].time, P(r1[0].open), P(r1[0].high), P(r1[0].low), P(r1[0].close), r1[0].tick_volume, is_new ? "true" : "false");
   }
   if(CopyRates(_Symbol, PERIOD_M15, 1, 1, r15) > 0)
      m15 = StringFormat("{\"time\":%I64d,\"open\":%s,\"high\":%s,\"low\":%s,\"close\":%s}",
                         (long)r15[0].time, P(r15[0].open), P(r15[0].high), P(r15[0].low), P(r15[0].close));
   string cur = AccountInfoString(ACCOUNT_CURRENCY);
   string hist = g_need_hist ? BuildHist() : "";
   return StringFormat(
      "{\"action\":\"heartbeat\",\"token\":\"%s\",\"ea\":\"TianfuExecutor/0.46\",\"account\":\"%I64d\",\"server\":\"%s\",\"symbol\":\"%s\",\"currency\":\"%s\","
      "\"balance\":%.2f,\"equity\":%.2f,\"credit\":%.2f,\"margin_level\":%.2f,\"floating\":%.2f,\"daily_pnl\":%.2f,\"realized_total\":%.2f,"
      "\"buy_lots\":%.2f,\"sell_lots\":%.2f,\"net_lots\":%.2f,\"magic\":%I64d,\"dry_run\":%s,\"server_time\":%I64d,\"trade_allowed\":%s,\"bots_daily_pnl\":%.2f,\"bots_floating\":%.2f,\"bots_realized_total\":%.2f,"
      "\"positions\":[%s],\"m1_ohlc\":%s,\"m15_ohlc\":%s%s}",
      JsonEsc(EA_TOKEN), (long)AccountInfoInteger(ACCOUNT_LOGIN), JsonEsc(AccountInfoString(ACCOUNT_SERVER)), _Symbol, cur,
      AccountInfoDouble(ACCOUNT_BALANCE), AccountInfoDouble(ACCOUNT_EQUITY),
      AccountInfoDouble(ACCOUNT_CREDIT), AccountInfoDouble(ACCOUNT_MARGIN_LEVEL), floating, OwnRealizedToday(), OwnRealizedTotal(),
      buy, sell, buy - sell, g_magic, Halted() ? "true" : "false", (long)TimeCurrent(), TradeAllowedJson(), BotsRealizedToday(), BotsFloating(), BotsRealizedTotal(), pos_json, m1, m15, hist);
}

//---------------------------------------------------------------- HTTP
bool Post(string url, string body, string &reply)
{
   char data[], result[];
   string headers = "Content-Type: application/json\r\n", rh;
   int n = StringToCharArray(body, data, 0, WHOLE_ARRAY, CP_UTF8);
   if(n > 0) ArrayResize(data, n - 1);
   ResetLastError();
   int code = WebRequest("POST", url, headers, TIMEOUT_MS, data, result, rh);
   if(code == 200) { reply = CharArrayToString(result, 0, WHOLE_ARRAY, CP_UTF8); return true; }
   PrintFormat("⚠️ WebRequest 失敗 code=%d err=%d url=%s", code, GetLastError(), url);
   return false;
}

// 由回應 JSON 抽 "cmd_text":"..."（唔用完整 JSON 解析；值入面冇引號同反斜線）
string ExtractCmdText(string reply)
{
   int k = StringFind(reply, "\"cmd_text\":\"");
   if(k < 0) return "";
   k += 12;
   int e = StringFind(reply, "\"", k);
   if(e < 0) return "";
   string s = StringSubstr(reply, k, e - k);
   StringReplace(s, "\\n", "\n");
   return s;
}

string Field(string &parts[], int n, string key)   // key=value 欄位
{
   for(int i = 0; i < n; i++)
      if(StringFind(parts[i], key + "=") == 0) return StringSubstr(parts[i], StringLen(key) + 1);
   return "";
}

void Ack(string id, bool ok, ulong ticket, string msg)
{
   string body = StringFormat("{\"action\":\"cmd_ack\",\"token\":\"%s\",\"id\":\"%s\",\"ok\":%s,\"ticket\":%I64u,\"message\":\"%s\",\"account\":%I64d}",
                              JsonEsc(EA_TOKEN), id, ok ? "true" : "false", ticket, JsonEsc(msg), (long)AccountInfoInteger(ACCOUNT_LOGIN));   // v0.38：回報帶登入號（服務核對 XAU_ACCOUNT）
   string reply;
   Post(g_url, body, reply);
}

//---------------------------------------------------------------- 執行指令
void Reject(string id, string line, string msg)        // 使用者 10-20：所有拒絕／略過都要喺「專家」分頁有一行紀錄
{
   Print("❌ 拒絕指令：", msg, " ｜ ", line);
   Ack(id, false, 0, msg);
}

void Execute(string line)
{
   string parts[];
   int n = StringSplit(line, '|', parts);
   if(n < 2) { Print("❌ 指令格式錯，略過：", line); return; }
   string op = parts[0], id = Field(parts, n, "id");
   if(id == "") { Print("⚠️ 指令冇 id，略過：", line); return; }
   if(Seen(id)) { Print("↩️ 重複 id，已執行過，略過：", line); return; }   // 心跳重送
   long magic = (long)StringToInteger(Field(parts, n, "magic"));
   if(magic != g_magic) { MarkSeen(id); Reject(id, line, "magic mismatch"); return; }
   MarkSeen(id);                                          // 先記，再執行：寧可漏一次，唔好重複落單
   if(TradeBlockedReason() != "")                        // 三個自動交易開關任何一個關，先回報原因，唔送單
   { Reject(id, line, "trade not allowed: " + TradeBlockedReason()); return; }
   trade.SetExpertMagicNumber(g_magic);
   trade.SetDeviationInPoints(SLIPPAGE_PTS);
   trade.SetTypeFillingBySymbol(_Symbol);                 // [v0.41] 按品種允許嘅成交方式（HK50 只准 IOC；CTrade 預設 FOK 會被拒「Unsupported filling mode」）

   if(op == "open")
   {
      string side = parts[1];
      double lots = NormalizeDouble(StringToDouble(parts[2]), 2);
      double sl = StringToDouble(Field(parts, n, "sl"));
      string tp_s = Field(parts, n, "tp");
      double tp = tp_s == "" ? 0.0 : StringToDouble(tp_s);
      if(Halted()) { Reject(id, line, "halted (TIANFU_HALT=1)"); return; }      // v0.44 緊急掣：唔開新倉（平倉照做）
      if(lots <= 0 || lots > MaxLots()) { Reject(id, line, StringFormat("lots out of range (%.2f, max %.2f)", lots, MaxLots())); return; }
      if(sl <= 0) { Reject(id, line, "no SL"); return; }                       // 冇止損唔開
      // 只管一張：已有自己嘅倉就唔開。[v0.42] 帶 add=1（#1312 加倉）：准喺「剛好一張、同方向」自己倉之上加第二張；兩張或以上、或者方向唔同一律拒絕
      bool add = (Field(parts, n, "add") == "1");
      int own = 0; long own_type = -1; ulong own_t = 0;
      for(int i = PositionsTotal() - 1; i >= 0; i--) { ulong t = PositionGetTicket(i); if(t != 0 && IsMine(t)) { own++; own_type = PositionGetInteger(POSITION_TYPE); own_t = t; } }
      if(own > 0 && !add) { Reject(id, line, StringFormat("already in position (ticket %I64u)", own_t)); return; }
      if(add)
      {
         long want = (side == "BUY") ? POSITION_TYPE_BUY : POSITION_TYPE_SELL;
         if(own != 1) { Reject(id, line, StringFormat("add needs exactly 1 own position (have %d)", own)); return; }
         if(own_type != want) { Reject(id, line, "add side differs from open position"); return; }
      }
      double px = StringToDouble(Field(parts, n, "px")), dev = StringToDouble(Field(parts, n, "dev"));   // v0.41：服務決策價同偏離上限（舊服務唔帶＝唔查）
      if(px > 0 && dev > 0)
      {
         double now_px = (side == "BUY") ? SymbolInfoDouble(_Symbol, SYMBOL_ASK) : SymbolInfoDouble(_Symbol, SYMBOL_BID);
         double adverse = (side == "BUY") ? now_px - px : px - now_px;            // 正＝向不利方向走咗
         if(adverse > dev) { Reject(id, line, StringFormat("price moved %.2f > dev %.2f (px %s now %s)", adverse, dev, P(px), P(now_px))); return; }
      }
      string note = Field(parts, n, "note");                                   // v0.39：註解「天覆陣 AI決策 <id>」／「天覆陣 跟單CTC <id>」（使用者 10-28）
      string cmt = "天覆陣 " + (note == "" ? "" : note + " ") + id;
      if(StringLen(cmt) > 31 && note != "")                                      // v0.40：超 31 字先截 note、保留完整 id（10-28 截圖 id 被切成 f41）
      {
         int room = 31 - StringLen("天覆陣 ") - 1 - StringLen(id);
         if(room < 0) room = 0;
         note = StringSubstr(note, 0, room);
         cmt = "天覆陣 " + (note == "" ? "" : note + " ") + id;
      }
      if(StringLen(cmt) > 31) cmt = StringSubstr(cmt, 0, 31);                     // MT5 註解上限 31 字
      bool ok = (side == "BUY") ? trade.Buy(lots, _Symbol, 0.0, sl, tp, cmt)
                                : trade.Sell(lots, _Symbol, 0.0, sl, tp, cmt);
      ulong ticket = ok ? trade.ResultOrder() : 0;
      PrintFormat("%s open %s %.2f sl=%s tp=%s → %s %s", ok ? "✅" : "❌", side, lots, P(sl), P(tp), trade.ResultRetcodeDescription(), id);
      Ack(id, ok, ticket, trade.ResultRetcodeDescription());
      return;
   }
   if(op == "close" || op == "modify")
   {
      double sl = StringToDouble(Field(parts, n, "sl"));
      string tp_s = Field(parts, n, "tp");
      double tp = tp_s == "" ? 0.0 : StringToDouble(tp_s);
      bool any = false, all_ok = true;
      string msg = "";
      for(int i = PositionsTotal() - 1; i >= 0; i--)
      {
         ulong t = PositionGetTicket(i);
         if(t == 0 || !IsMine(t)) continue;
         any = true;
         bool ok = (op == "close") ? trade.PositionClose(t) : trade.PositionModify(t, sl, tp);
         all_ok = all_ok && ok;
         msg += trade.ResultRetcodeDescription() + ";";
         PrintFormat("%s %s ticket=%I64u → %s %s", ok ? "✅" : "❌", op, t, trade.ResultRetcodeDescription(), id);
      }
      if(!any) { Reject(id, line, "no own position"); return; }
      Ack(id, all_ok, 0, msg);
      return;
   }
   Reject(id, line, "unknown op " + op);
}

//---------------------------------------------------------------- 事件
int OnInit()
{
   g_me = 1.0 + (double)(ChartID() % 1000000000);              // 鎖 id＝圖表 id（同一終端每張圖唔同；重新編譯同一張圖 id 唔變，搶得返自己）
   g_start = TimeLocal();
   SetMagic(0);
   EventSetTimer(INTERVAL_SEC);
   PrintFormat("🌌 天覆陣執行器 v0.46 啟動 symbol=%s（零設定：自動搵簿、一圖一簿；第一次搵簿喺 %d 秒後）", _Symbol, INTERVAL_SEC);
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason) { Release(); EventKillTimer(); }

void OnTimer()
{
   if(ArraySize(g_disc_m) == 0 || TimeLocal() - g_last_disc >= INTERVAL_SEC) Discover();   // 每分鐘重新搵（新增簿、服務改 env）
   EnsureClaim();
   if(g_magic <= 0)
   {
      if(TimeLocal() - g_last_idle_msg >= 600)
      {
         g_last_idle_msg = TimeLocal();
         PrintFormat("💤 閒置：本商品 %d 本簿都有其他圖負責（或者未搵到簿）；冇圖負責：真倉 %s／資料源 %s", ArraySize(g_disc_m), UnclaimedOf(true) == "" ? "冇" : UnclaimedOf(true), UnclaimedOf(false) == "" ? "冇" : UnclaimedOf(false));
      }
      return;
   }
   string reply;
   if(!Post(g_url, BuildHeartbeat(), reply)) return;
   g_need_hist = (StringFind(reply, "\"need_history\":true") >= 0);   // 服務話 M15 唔夠先再回填
   string cmds = ExtractCmdText(reply);
   if(cmds == "") return;
   string lines[];
   int n = StringSplit(cmds, '\n', lines);
   for(int i = 0; i < n; i++)
   {
      string line = lines[i];
      StringTrimLeft(line); StringTrimRight(line);
      if(line != "") Execute(line);
   }
}
