//+------------------------------------------------------------------+
//| 🌌 天覆陣 ExportSwaps.mq5 v1.0（2026-11-18，未編譯、未測）          |
//| 用途：一次過匯出券商所有產品嘅隔夜利息（swap）同合約規格，            |
//|       畀 IDEAS #1742／#1743 外匯影子用實際 swap 計套息。             |
//| 純讀取：唔落單、唔改任何設定、唔連網。                              |
//|                                                                  |
//| 用法：                                                            |
//|  1. 將呢個檔放入 MT5「檔案 → 打開資料夾 → MQL5/Scripts」，          |
//|     喺 MetaEditor 撳「編譯」（或者重開 MT5 自動編譯）。              |
//|  2. 導航器 → 腳本 → 拖 ExportSwaps 落任何一張圖。                   |
//|  3. 完成會彈訊息；檔案喺「檔案 → 打開資料夾 → MQL5/Files」：          |
//|     swaps_<伺服器>_<日期>.csv。將個 CSV 上載畀 Claude 就得。          |
//| 輸出唔包括戶口號碼同金額（只有戶口貨幣）。                           |
//+------------------------------------------------------------------+
#property copyright "智能諸葛亮 天覆陣"
#property version   "1.00"
#property script_show_inputs

input bool InpAllSymbols = true;   // true＝伺服器全部產品；false＝只限「市場報價」入面嘅

string SwapModeName(long m)
{
   switch((int)m)
   {
      case SYMBOL_SWAP_MODE_DISABLED:         return "DISABLED";
      case SYMBOL_SWAP_MODE_POINTS:           return "POINTS";
      case SYMBOL_SWAP_MODE_CURRENCY_SYMBOL:  return "CURRENCY_SYMBOL";
      case SYMBOL_SWAP_MODE_CURRENCY_MARGIN:  return "CURRENCY_MARGIN";
      case SYMBOL_SWAP_MODE_CURRENCY_DEPOSIT: return "CURRENCY_DEPOSIT";
      case SYMBOL_SWAP_MODE_INTEREST_CURRENT: return "INTEREST_CURRENT";
      case SYMBOL_SWAP_MODE_INTEREST_OPEN:    return "INTEREST_OPEN";
      case SYMBOL_SWAP_MODE_REOPEN_CURRENT:   return "REOPEN_CURRENT";
      case SYMBOL_SWAP_MODE_REOPEN_BID:       return "REOPEN_BID";
   }
   return "UNKNOWN(" + IntegerToString(m) + ")";
}

string DayName(long d)
{
   string n[7] = {"SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"};
   return (d >= 0 && d < 7) ? n[(int)d] : IntegerToString(d);
}

string TradeModeName(long m)
{
   switch((int)m)
   {
      case SYMBOL_TRADE_MODE_DISABLED:  return "DISABLED";
      case SYMBOL_TRADE_MODE_LONGONLY:  return "LONGONLY";
      case SYMBOL_TRADE_MODE_SHORTONLY: return "SHORTONLY";
      case SYMBOL_TRADE_MODE_CLOSEONLY: return "CLOSEONLY";
      case SYMBOL_TRADE_MODE_FULL:      return "FULL";
   }
   return IntegerToString(m);
}

// 每手每晚大約幾多戶口貨幣（只計 POINTS 同 CURRENCY_DEPOSIT 兩種；其他留空，由 Claude 按 mode 計）
string PerLotMoney(string sym, long mode, double sw)
{
   if(mode == SYMBOL_SWAP_MODE_CURRENCY_DEPOSIT)
      return DoubleToString(sw, 4);
   if(mode == SYMBOL_SWAP_MODE_POINTS)
   {
      double pt = SymbolInfoDouble(sym, SYMBOL_POINT);
      double tv = SymbolInfoDouble(sym, SYMBOL_TRADE_TICK_VALUE);
      double ts = SymbolInfoDouble(sym, SYMBOL_TRADE_TICK_SIZE);
      if(ts > 0 && tv > 0)
         return DoubleToString(sw * pt / ts * tv, 4);
   }
   return "";
}

string Clean(string s)
{
   StringReplace(s, ",", " ");
   StringReplace(s, "\"", "'");
   StringReplace(s, "\r", " ");
   StringReplace(s, "\n", " ");
   return s;
}

void OnStart()
{
   string server = AccountInfoString(ACCOUNT_SERVER);
   string acc_ccy = AccountInfoString(ACCOUNT_CURRENCY);
   string safe = server;
   StringReplace(safe, " ", "_"); StringReplace(safe, "/", "_"); StringReplace(safe, "\\", "_"); StringReplace(safe, ":", "_");
   MqlDateTime t; TimeToStruct(TimeCurrent(), t);
   string fname = StringFormat("swaps_%s_%04d%02d%02d.csv", safe, t.year, t.mon, t.day);

   int fh = FileOpen(fname, FILE_WRITE | FILE_CSV | FILE_ANSI, ',');
   if(fh == INVALID_HANDLE)
   {
      Alert("ExportSwaps：開唔到檔案 ", fname, "，錯誤 ", GetLastError());
      return;
   }
   FileWrite(fh, "# server", server, "account_currency", acc_ccy, "server_time", TimeToString(TimeCurrent(), TIME_DATE | TIME_SECONDS));
   FileWrite(fh, "symbol", "path", "description", "trade_mode", "swap_mode", "swap_long", "swap_short", "triple_day",
             "swap_long_per_lot_acc", "swap_short_per_lot_acc", "contract_size", "digits", "point", "tick_size", "tick_value",
             "base_ccy", "profit_ccy", "margin_ccy", "spread_points_now", "bid", "ask", "volume_min", "volume_step");

   int total = SymbolsTotal(!InpAllSymbols ? true : false);
   int done = 0, fx7 = 0;
   for(int i = 0; i < total; i++)
   {
      string sym = SymbolName(i, !InpAllSymbols ? true : false);
      if(sym == "") continue;
      bool was = (bool)SymbolInfoInteger(sym, SYMBOL_SELECT);
      if(!was) SymbolSelect(sym, true);          // 暫時加入市場報價，tick_value 先準

      long mode = SymbolInfoInteger(sym, SYMBOL_SWAP_MODE);
      double sl = SymbolInfoDouble(sym, SYMBOL_SWAP_LONG);
      double ss = SymbolInfoDouble(sym, SYMBOL_SWAP_SHORT);
      int dg = (int)SymbolInfoInteger(sym, SYMBOL_DIGITS);
      FileWrite(fh, sym, Clean(SymbolInfoString(sym, SYMBOL_PATH)), Clean(SymbolInfoString(sym, SYMBOL_DESCRIPTION)),
                TradeModeName(SymbolInfoInteger(sym, SYMBOL_TRADE_MODE)), SwapModeName(mode),
                DoubleToString(sl, 6), DoubleToString(ss, 6), DayName(SymbolInfoInteger(sym, SYMBOL_SWAP_ROLLOVER3DAYS)),
                PerLotMoney(sym, mode, sl), PerLotMoney(sym, mode, ss),
                DoubleToString(SymbolInfoDouble(sym, SYMBOL_TRADE_CONTRACT_SIZE), 2), IntegerToString(dg),
                DoubleToString(SymbolInfoDouble(sym, SYMBOL_POINT), dg), DoubleToString(SymbolInfoDouble(sym, SYMBOL_TRADE_TICK_SIZE), dg),
                DoubleToString(SymbolInfoDouble(sym, SYMBOL_TRADE_TICK_VALUE), 6),
                SymbolInfoString(sym, SYMBOL_CURRENCY_BASE), SymbolInfoString(sym, SYMBOL_CURRENCY_PROFIT), SymbolInfoString(sym, SYMBOL_CURRENCY_MARGIN),
                IntegerToString(SymbolInfoInteger(sym, SYMBOL_SPREAD)),
                DoubleToString(SymbolInfoDouble(sym, SYMBOL_BID), dg), DoubleToString(SymbolInfoDouble(sym, SYMBOL_ASK), dg),
                DoubleToString(SymbolInfoDouble(sym, SYMBOL_VOLUME_MIN), 2), DoubleToString(SymbolInfoDouble(sym, SYMBOL_VOLUME_STEP), 2));
      done++;
      if(StringFind(sym, "EURUSD") == 0 || StringFind(sym, "GBPUSD") == 0 || StringFind(sym, "USDJPY") == 0 || StringFind(sym, "USDCHF") == 0 ||
         StringFind(sym, "USDCAD") == 0 || StringFind(sym, "AUDUSD") == 0 || StringFind(sym, "NZDUSD") == 0)
      {
         fx7++;
         PrintFormat("%s  swap_mode=%s  long=%.4f  short=%.4f  三倍日=%s", sym, SwapModeName(mode), sl, ss, DayName(SymbolInfoInteger(sym, SYMBOL_SWAP_ROLLOVER3DAYS)));
      }
      if(!was) SymbolSelect(sym, false);         // 還原（有圖表或者持倉嘅會揀唔走，冇影響）
   }
   FileClose(fh);
   string msg = StringFormat("ExportSwaps 完成：%d 個產品（7 個主要貨幣對搵到 %d 個）→ MQL5/Files/%s", done, fx7, fname);
   Print(msg);
   Alert(msg);
}
//+------------------------------------------------------------------+
