//+------------------------------------------------------------------+
//|                                              YoogiECBAuto_v2.mq5 |
//|  Yoogi ECB Auto v2.00 (EA #2 — Independent from YoogiGotobiAuto) |
//|  EURUSD Pre-Fix Drift (10:00 -> 13:59:45 CET/CEST, Tue-Fri,      |
//|  skip 1st Friday NFP, scale-invariant vol20 > vol60 regime).     |
//|  NO martingale, NO DCA, NO grid. Hard broker-side SL 1.0%.       |
//|  Default: Demo=true, Live=false (verify Demo 2-3 months first!). |
//+------------------------------------------------------------------+
#property strict
#property version   "2.00"
#property description "Yoogi ECB Auto v2.00 - Cam vao EURUSDm & bam chay (EA #2 doc lap Gotobi)"
#property description "Ban EURUSD 10:00->13:59:45 CET (T3-T6, bo NFP, loc vol20>vol60), swap=0."
#property description "Mac dinh chi cho phep Tester va Demo. Giu InpAllowLive=false den khi Demo dat."

#include <Trade\Trade.mqh>

//--- CHI 3 THONG SO DON GIAN CHO NGUOI DUNG PHO THONG
enum ENUM_YOOGI_ECB_MODE
{
   MODE_BALANCED = 0, // Can bang - Khuyen dung (7.0x, muc tieu >=18%/nam, DD lich su ~13-15%)
   MODE_SAFE     = 1, // An toan hon (5.5x, DD lich su ~10-12%)
   MODE_GROWTH   = 2  // Loi nhuan cao hon (8.0x, tran mo hinh 28%)
};

input ENUM_YOOGI_ECB_MODE InpMode      = MODE_BALANCED; // Che do rui ro (mac dinh: Can bang)
input bool                InpAllowDemo = true;          // Cho phep chay Demo (khuyen nghi test 2-3 thang)
input bool                InpAllowLive = false;         // Cho phep chay tien that (GIU false den khi Demo dat!)

//--- Hang so ky thuat da kiem dinh (co dinh de tranh nham lan thong so)
const int    CFG_SERVER_UTC_OFFSET = 0;         // Exness MT5 = UTC+0 (khong DST)
const bool   CFG_TUE_FRI_ONLY      = true;      // Bo Thu 2 (Welch t=+3.13, p=0.0018)
const bool   CFG_SKIP_FIRST_FRI    = true;      // Bo Thu 6 dau thang (NFP: DEV -1.80, OOS -2.02 bp, p=0.025)
const bool   CFG_USE_VOL_EXPANSION = true;      // Chi danh khi vol20 > vol60 (ty le khong tham so!)
const bool   CFG_BANK_YEAR_END     = true;      // Bo 24-26/12, 31/12, 01-03/01
const int    CFG_ENTRY_HOUR_CET    = 10;        // 10:00:00 CET/CEST (15:00 he / 16:00 dong gio VN)
const int    CFG_ENTRY_WIN_SEC     = 180;       // Cua so thu khop (3 phut)
const int    CFG_EXIT_HOUR_CET     = 13;        // 13:59:45 CET/CEST (thoat som 15s truoc 14:00 CET / 13:00 LDN)
const int    CFG_EXIT_MIN_CET      = 59;
const int    CFG_EXIT_SEC_CET      = 45;
const double CFG_HARD_STOP_PCT     = 1.0;       // Cat lo cung broker-side 1.0%
const double CFG_MAX_SPREAD_PIPS   = 2.0;       // Spread toi da de MO lenh (pip) — khong chan dong lenh
const double CFG_MAX_MARGIN_PCT    = 80.0;      // Tran margin toi da (% equity)
const double CFG_DD_HALT_PCT       = 25.0;      // Dung han neu DD equity thuc te cham 25%
const double CFG_TAIL_BUDGET_PCT   = 28.0;      // Tran lo mo hinh tu dinh
const double CFG_GAP_STRESS_PCT    = 3.0;       // Gia dinh gap nguoc 3.0% khi co lot trong drawdown
const int    CFG_DEVIATION_PTS     = 20;        // Do lech gia toi da (points)
const ulong  CFG_MAGIC             = 202612320; // Tach biet hoan toan voi YoogiGotobiAuto (202612240..44)

CTrade                  g_trade;
string                  g_sym         = "";
int                     g_digits      = 5;
double                  g_point       = 0.0;
double                  g_pipSize     = 0.0;
double                  g_contract    = 0.0;
double                  g_lotMin      = 0.0;
double                  g_lotStep     = 0.0;
double                  g_lotMax      = 0.0;
int                     g_lotDigits   = 0;
ENUM_ORDER_TYPE_FILLING g_filling;

double                  g_leverage    = 7.0;
string                  g_modeName    = "Can bang";
bool                    g_isTester    = false;
bool                    g_tzWarn      = false;
string                  g_stateKey    = "";
double                  g_peakEquity  = 0.0;
bool                    g_ddHalted    = false;
int                     g_lastDate    = 0;
long                    g_lastQuote   = 0;
datetime                g_lastAttempt = 0;
datetime                g_lastCloseSec= 0;
int                     g_budgetDate  = 0;
double                  g_cycleCap    = -1.0;
int                     g_csvHandle   = INVALID_HANDLE;
int                     g_tradeEvents = 0;
datetime                g_lastPanel   = 0;
int                     g_volDate     = 0;
bool                    g_volOk       = false;
double                  g_lastVRatio  = 0.0;

int LastSundayOfMonth(const int year, const int month)
{
   MqlDateTime m = {};
   m.year = year; m.mon = month; m.day = 31; m.hour = 1;
   TimeToStruct(StructToTime(m), m);
   return 31 - m.day_of_week;
}

int EuUtcOffsetHours(const datetime utc)
{
   MqlDateTime m;
   TimeToStruct(utc, m);
   if(m.mon < 3 || m.mon > 10) return 1;
   if(m.mon > 3 && m.mon < 10) return 2;
   int ls = LastSundayOfMonth(m.year, m.mon);
   if(m.mon == 3)
   {
      if(m.day > ls) return 2;
      if(m.day < ls) return 1;
      return (m.hour >= 1) ? 2 : 1;
   }
   if(m.day < ls) return 2;
   if(m.day > ls) return 1;
   return (m.hour >= 1) ? 1 : 2;
}

int DateKey(const MqlDateTime &dt) { return dt.year * 10000 + dt.mon * 100 + dt.day; }

int CetDate(const datetime utc)
{
   MqlDateTime m;
   TimeToStruct(utc + EuUtcOffsetHours(utc) * 3600, m);
   return DateKey(m);
}

bool IsTradeDay(const MqlDateTime &cet)
{
   if(cet.day_of_week < 1 || cet.day_of_week > 5) return false;
   if(CFG_TUE_FRI_ONLY && cet.day_of_week == 1) return false;
   if(CFG_SKIP_FIRST_FRI && cet.day_of_week == 5 && cet.day <= 7) return false;
   if(CFG_BANK_YEAR_END &&
      ((cet.mon == 12 && ((cet.day >= 24 && cet.day <= 26) || cet.day == 31)) ||
       (cet.mon == 1 && cet.day <= 3)))
      return false;
   return true;
}

// Strictly causal: uses ONLY completed D1 bars (shift 1..61, never bar 0!).
// Returns true if 20-day realized log-return std > 60-day realized log-return std.
bool CheckVolExpansion(const int date)
{
   if(!CFG_USE_VOL_EXPANSION) return true;
   if(date == g_volDate) return g_volOk;
   double closes[];
   ArraySetAsSeries(closes, false);
   int got = CopyClose(g_sym, PERIOD_D1, 1, 61, closes);
   if(got < 61)
   {
      g_volDate = date;
      g_volOk = false;
      g_lastVRatio = 0.0;
      return false;
   }
   double rets[60];
   double sum60 = 0.0, sum20 = 0.0;
   for(int i = 0; i < 60; i++)
   {
      if(closes[i] <= 0.0 || closes[i + 1] <= 0.0) return false;
      rets[i] = MathLog(closes[i + 1] / closes[i]);
      sum60 += rets[i];
      if(i >= 40) sum20 += rets[i];
   }
   double m60 = sum60 / 60.0;
   double m20 = sum20 / 20.0;
   double v60 = 0.0, v20 = 0.0;
   for(int i = 0; i < 60; i++)
   {
      double d6 = rets[i] - m60;
      v60 += d6 * d6;
      if(i >= 40)
      {
         double d2 = rets[i] - m20;
         v20 += d2 * d2;
      }
   }
   double sd60 = MathSqrt(v60 / 59.0);
   double sd20 = MathSqrt(v20 / 19.0);
   g_volDate = date;
   g_lastVRatio = (sd60 > 0.0) ? (sd20 / sd60) : 0.0;
   g_volOk = (sd60 > 0.0 && sd20 > sd60);
   return g_volOk;
}

ENUM_ORDER_TYPE_FILLING PickFilling(const string sym)
{
   long fm = SymbolInfoInteger(sym, SYMBOL_FILLING_MODE);
   if((fm & SYMBOL_FILLING_FOK) == SYMBOL_FILLING_FOK) return ORDER_FILLING_FOK;
   if((fm & SYMBOL_FILLING_IOC) == SYMBOL_FILLING_IOC) return ORDER_FILLING_IOC;
   return ORDER_FILLING_RETURN;
}

double FloorLots(const double lots)
{
   if(lots < g_lotMin) return 0.0;
   double steps = MathFloor((lots + 1e-9) / g_lotStep);
   return NormalizeDouble(steps * g_lotStep, g_lotDigits);
}

double OrderVolumeLimit(const datetime utc)
{
   double mx = SymbolInfoDouble(g_sym, SYMBOL_VOLUME_MAX);
   int uh = (int)((long)utc % 86400) / 3600;
   bool night = (uh < 7 || uh >= 21);
   return MathMin(mx, night ? 100.0 : 200.0);
}

bool FreshTick(MqlTick &tk, const datetime now)
{
   return SymbolInfoTick(g_sym, tk) && tk.bid > 0.0 && tk.ask >= tk.bid &&
          tk.time <= now && tk.time >= now - 5;
}

double HardStopSell(const double px)
{
   return NormalizeDouble(px * (1.0 + CFG_HARD_STOP_PCT / 100.0), g_digits);
}

double SlipBps(const bool buy, const double quote, const double fill)
{
   return (quote > 0.0 && fill > 0.0) ? (buy ? fill - quote : quote - fill) / quote * 10000.0 : 0.0;
}

void MarkEntry(const int date)
{
   g_lastDate = date;
   if(!g_isTester)
   {
      GlobalVariableSet(g_stateKey + ".last", date);
      GlobalVariablesFlush();
   }
}

void LogCsv(const int dt_key, const string ev, const double vol, const double sig_px,
            const double fill_px, const double slip_bp, const double sp_pips, const string note)
{
   if(g_csvHandle == INVALID_HANDLE) return;
   datetime utc = (g_isTester ? TimeCurrent() : TimeTradeServer()) - CFG_SERVER_UTC_OFFSET * 3600;
   FileWrite(g_csvHandle, StringFormat("%d,%s,%s,%s,%.2f,%.5f,%.5f,%.2f,%.2f,%.2f,%.2f,%s",
             dt_key, g_sym, ev, TimeToString(utc, TIME_DATE|TIME_SECONDS),
             vol, sig_px, fill_px, slip_bp, sp_pips,
             AccountInfoDouble(ACCOUNT_BALANCE), AccountInfoDouble(ACCOUNT_EQUITY), note));
   if(!g_isTester) FileFlush(g_csvHandle);
}

int CountOurOpen()
{
   int c = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      if(PositionGetTicket(i) == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) == g_sym &&
         (ulong)PositionGetInteger(POSITION_MAGIC) == CFG_MAGIC)
         c++;
   }
   return c;
}

double RiskCapital(const int date, const double eq, string &diag)
{
   string key = g_stateKey + ".cap." + (string)date;
   if(date != g_budgetDate)
   {
      g_budgetDate = date;
      g_cycleCap = -1.0;
      if(!g_isTester && GlobalVariableCheck(key))
         g_cycleCap = GlobalVariableGet(key);
   }
   double stress = g_leverage * (CFG_GAP_STRESS_PCT / 100.0 + 0.0001);
   if(stress <= 0.0) return 0.0;
   double peak = MathMax(g_peakEquity, eq);
   double room = MathMax(0.0, eq - peak * (1.0 - CFG_TAIL_BUDGET_PCT / 100.0));
   double cap = MathMin(eq, room / stress);
   if(g_cycleCap >= 0.0) cap = MathMin(cap, g_cycleCap);
   if(cap != g_cycleCap)
   {
      if(!g_isTester)
      {
         if(GlobalVariableSet(key, cap) == 0) return 0.0;
         GlobalVariablesFlush();
      }
      g_cycleCap = cap;
   }
   diag = StringFormat("|vr=%.3f|cap=%.2f|eq=%.2f|peak=%.2f", g_lastVRatio, cap, eq, peak);
   return cap;
}

void ProcessCloses(const int date, const int sod, const datetime now, const datetime utc, const int exit_sec)
{
   if(PositionsTotal() == 0) return;
   bool can_close = (g_lastCloseSec != now);
   MqlTick tk;
   bool valid = FreshTick(tk, now);
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) != g_sym ||
         (ulong)PositionGetInteger(POSITION_MAGIC) != CFG_MAGIC) continue;

      int open_d = CetDate((datetime)PositionGetInteger(POSITION_TIME) - CFG_SERVER_UTC_OFFSET * 3600);
      double stop = HardStopSell(PositionGetDouble(POSITION_PRICE_OPEN));
      double inst = PositionGetDouble(POSITION_SL);
      string reason = "";
      if(g_ddHalted) reason = "DD_GUARD";
      else if(date != open_d || sod >= exit_sec) reason = "TIME";
      else if(valid && stop > 0.0 && tk.ask >= stop) reason = "HARD_STOP";
      else if(valid && stop > 0.0 && (inst <= 0.0 || inst > stop) && can_close)
      {
         g_lastCloseSec = now;
         if(!g_trade.PositionModify(ticket, stop, PositionGetDouble(POSITION_TP)) ||
            g_trade.ResultRetcode() != TRADE_RETCODE_DONE)
            reason = "SL_REPAIR_FAILED";
      }
      if(reason == "") continue;
      datetime due = now - (sod - exit_sec);
      if(valid && can_close && (reason != "TIME" || date != open_d || tk.time >= due))
      {
         g_lastCloseSec = now;
         double vol = PositionGetDouble(POSITION_VOLUME);
         double req_vol = FloorLots(MathMin(vol, OrderVolumeLimit(utc)));
         if(req_vol <= 0.0) continue;
         if(vol - req_vol > 1e-8 && vol - req_vol < g_lotMin - 1e-8)
            req_vol = FloorLots(vol - g_lotMin);
         if(req_vol <= 0.0) continue;
         MqlTradeRequest req = {}; MqlTradeResult res = {};
         req.action = TRADE_ACTION_DEAL; req.symbol = g_sym; req.position = ticket;
         req.magic = CFG_MAGIC; req.type = ORDER_TYPE_BUY; req.type_filling = g_filling;
         req.volume = req_vol; req.price = tk.ask; req.deviation = CFG_DEVIATION_PTS;
         bool ok = OrderSend(req, res) &&
                   (res.retcode == TRADE_RETCODE_DONE || res.retcode == TRADE_RETCODE_DONE_PARTIAL) &&
                   res.volume > 0.0 && res.price > 0.0;
         LogCsv(date, ok ? "CLOSE" : "CLOSE_FAIL", ok ? res.volume : req.volume, req.price, res.price,
                SlipBps(true, req.price, res.price), (tk.ask - tk.bid) / g_pipSize,
                StringFormat("%s|rc=%u|ticket=%I64u", reason, res.retcode, ticket));
      }
   }
}

void TryOpen(const int date, const int sod, const datetime now, const datetime utc, const int entry_sec)
{
   if(g_ddHalted || date == g_lastDate || CountOurOpen() > 0) return;
   if(!CheckVolExpansion(date))
   {
      MarkEntry(date);
      LogCsv(date, "SKIP_VOL", 0.0, 0.0, 0.0, 0.0, 0.0, StringFormat("vr=%.3f<=1.0", g_lastVRatio));
      return;
   }
   MqlTick tk;
   datetime start = now - (sod - entry_sec);
   if(!FreshTick(tk, now) || tk.time < start || tk.time_msc == g_lastQuote || g_lastAttempt == now) return;
   double sp_pips = (tk.ask - tk.bid) / g_pipSize;
   if(sp_pips > CFG_MAX_SPREAD_PIPS) return;

   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   double mid = 0.5 * (tk.bid + tk.ask);
   double lot_usd = g_contract * mid;
   if(eq <= 0.0 || lot_usd <= 1000.0) return;

   string diag;
   double ref_eq = RiskCapital(date, eq, diag);
   double rem = FloorLots(ref_eq * g_leverage / lot_usd);
   bool locked = false;
   g_lastQuote = tk.time_msc;
   g_lastAttempt = now;
   datetime deadline = start + CFG_ENTRY_WIN_SEC;
   for(int part = 0; rem >= g_lotMin - 1e-9 && part < 10; part++)
   {
      datetime rnow = g_isTester ? TimeCurrent() : TimeTradeServer();
      if(rnow >= deadline || !FreshTick(tk, rnow)) break;
      sp_pips = (tk.ask - tk.bid) / g_pipSize;
      if(sp_pips > CFG_MAX_SPREAD_PIPS) break;
      MqlTradeRequest req = {}; MqlTradeCheckResult chk = {}; MqlTradeResult res = {};
      req.action = TRADE_ACTION_DEAL; req.symbol = g_sym; req.magic = CFG_MAGIC;
      req.type = ORDER_TYPE_SELL; req.price = tk.bid; req.sl = HardStopSell(req.price);
      req.type_filling = g_filling; req.deviation = CFG_DEVIATION_PTS;
      req.comment = StringFormat("YECB2_%d", date);
      double margin = 0.0;
      if(!OrderCalcMargin(req.type, g_sym, 1.0, req.price, margin) || margin <= 0.0) break;
      double budget = MathMin(AccountInfoDouble(ACCOUNT_EQUITY) * CFG_MAX_MARGIN_PCT / 100.0 - AccountInfoDouble(ACCOUNT_MARGIN),
                              AccountInfoDouble(ACCOUNT_MARGIN_FREE));
      req.volume = FloorLots(MathMin(MathMin(rem, OrderVolumeLimit(rnow - CFG_SERVER_UTC_OFFSET * 3600)), budget / margin));
      if(req.volume <= 0.0) break;
      if(!OrderCheck(req, chk) || chk.equity <= 0.0 || chk.margin_free < 0.0 ||
         chk.margin > chk.equity * CFG_MAX_MARGIN_PCT / 100.0)
      {
         LogCsv(date, "CHECK_FAIL", req.volume, req.price, 0.0, 0.0, sp_pips,
                StringFormat("rc=%u|free=%.2f", chk.retcode, chk.margin_free));
         break;
      }
      bool sent = OrderSend(req, res);
      uint rc = res.retcode;
      if(sent && (rc == TRADE_RETCODE_DONE || rc == TRADE_RETCODE_DONE_PARTIAL) && res.volume > 0.0)
      {
         if(!locked) MarkEntry(date);
         locked = true; rem -= res.volume; g_tradeEvents++;
         LogCsv(date, "OPEN_SELL", res.volume, req.price, res.price,
                SlipBps(false, req.price, res.price), sp_pips,
                StringFormat("OK%s|rc=%u|deal=%I64u", diag, rc, res.deal));
         if(rc == TRADE_RETCODE_DONE_PARTIAL) break;
      }
      else
      {
         if(rc == TRADE_RETCODE_PLACED || rc == TRADE_RETCODE_TIMEOUT || rc == TRADE_RETCODE_CONNECTION ||
            rc == TRADE_RETCODE_DONE || rc == TRADE_RETCODE_DONE_PARTIAL)
         {
            MarkEntry(date); locked = true;
         }
         LogCsv(date, "OPEN_FAIL", req.volume, req.price, 0.0, 0.0, sp_pips,
                StringFormat("rc=%u|order=%I64u", rc, res.order));
         break;
      }
   }
   if(locked && rem >= g_lotMin - 1e-9)
      LogCsv(date, "UNFILLED", rem, 0.0, 0.0, 0.0, 0.0, "partial");
}

string NextWindowText(const datetime utc_now)
{
   for(int d = 0; d <= 15; d++)
   {
      datetime cand_utc = utc_now + d * 86400;
      int off = EuUtcOffsetHours(cand_utc);
      MqlDateTime m;
      TimeToStruct(cand_utc + off * 3600, m);
      if(IsTradeDay(m))
      {
         int vn_in = 10 - off + 7;
         return StringFormat("%02d/%02d/%04d (%02d:00 -> %02d:59:45 gio VN)", m.day, m.mon, m.year, vn_in, vn_in + 3);
      }
   }
   return "Chua xac dinh";
}

void UpdatePanel(const datetime now, const datetime utc)
{
   if(g_isTester || (now - g_lastPanel < 15 && g_lastPanel != 0)) return;
   g_lastPanel = now;
   MqlDateTime cm; TimeToStruct(utc + EuUtcOffsetHours(utc) * 3600, cm);
   CheckVolExpansion(DateKey(cm));
   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   double dd = (g_peakEquity > 0.0) ? MathMax(0.0, (1.0 - eq / g_peakEquity) * 100.0) : 0.0;
   ENUM_ACCOUNT_TRADE_MODE am = (ENUM_ACCOUNT_TRADE_MODE)AccountInfoInteger(ACCOUNT_TRADE_MODE);
   string acc_str = (am == ACCOUNT_TRADE_MODE_DEMO) ? "DEMO" : "REAL";
   string dst_str = (EuUtcOffsetHours(utc) == 2) ? "CEST (he)" : "CET (dong)";
   string vol_str = g_volOk ? StringFormat("BAT (vol20/vol60 = %.2f > 1.00)", g_lastVRatio)
                            : StringFormat("TAM NGHI (vol20/vol60 = %.2f <= 1.00)", g_lastVRatio);
   string tz_line = g_tzWarn ? "\nCANH BAO: Gio server KHAC UTC+0! Hay kiem tra lai san!" : "";
   string status = g_ddHalted ? "DA DUNG (cham nguong DD 25%)" :
                   (TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) ? "DANG CHAY BINH THUONG" : "CHUA BAT ALGO TRADING!");
   Comment(StringFormat(
      "=== YOOGI ECB AUTO v2.00 (EA #2 — Doc lap Gotobi) ===\n"
      "Tai khoan: %s | Trang thai: %s\n"
      "Che do: %s | Cap: %s | SL cung: %.1f%%\n"
      "Bo loc bien dong: %s | Bo NFP & Thu 2\n"
      "Mui gio EU: %s | Khong giu qua dem (swap=0)\n"
      "Dinh von: %.2f USD | Hien tai: %.2f USD | DD: %.2f%% / 25%%\n"
      "Phien tiep theo: %s\n"
      "Luu y: Ket qua backtest khong bao dam loi nhuan tuong lai.%s",
      acc_str, status, g_modeName, g_sym, CFG_HARD_STOP_PCT,
      vol_str, dst_str, g_peakEquity, eq, dd, NextWindowText(utc), tz_line
   ));
}

void ProcessAll()
{
   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   if(!g_ddHalted)
   {
      if(eq > g_peakEquity)
      {
         g_peakEquity = eq;
         if(!g_isTester) GlobalVariableSet(g_stateKey + ".peak", g_peakEquity);
      }
      if(g_peakEquity > 0.0 && (1.0 - eq / g_peakEquity) * 100.0 >= CFG_DD_HALT_PCT)
      {
         g_ddHalted = true;
         if(!g_isTester)
         {
            GlobalVariableSet(g_stateKey + ".halt", 1.0);
            GlobalVariablesFlush();
         }
         PrintFormat("[YECBAUTO2] DD guard halted! eq=%.2f peak=%.2f", eq, g_peakEquity);
      }
   }

   datetime now = g_isTester ? TimeCurrent() : TimeTradeServer();
   if(now <= 0) return;
   datetime utc = now - CFG_SERVER_UTC_OFFSET * 3600;
   UpdatePanel(now, utc);

   datetime cet = utc + EuUtcOffsetHours(utc) * 3600;
   int sod = (int)(cet % 86400);
   int entry_sec = CFG_ENTRY_HOUR_CET * 3600;
   int exit_sec  = CFG_EXIT_HOUR_CET * 3600 + CFG_EXIT_MIN_CET * 60 + CFG_EXIT_SEC_CET;
   bool in_entry = (sod >= entry_sec && sod < entry_sec + CFG_ENTRY_WIN_SEC);
   if(PositionsTotal() == 0 && OrdersTotal() == 0 && !in_entry) return;

   MqlDateTime m; TimeToStruct(cet, m);
   int date = DateKey(m);
   ProcessCloses(date, sod, now, utc, exit_sec);
   if(g_ddHalted || !in_entry || !IsTradeDay(m)) return;

   for(int i = OrdersTotal() - 1; i >= 0; i--)
   {
      if(OrderGetTicket(i) == 0) continue;
      if(OrderGetString(ORDER_SYMBOL) == g_sym && (ulong)OrderGetInteger(ORDER_MAGIC) == CFG_MAGIC)
         return;
   }
   TryOpen(date, sod, now, utc, entry_sec);
}

int OnInit()
{
   g_isTester = (bool)MQLInfoInteger(MQL_TESTER);
   ENUM_ACCOUNT_TRADE_MODE amode = (ENUM_ACCOUNT_TRADE_MODE)AccountInfoInteger(ACCOUNT_TRADE_MODE);
   if(!g_isTester)
   {
      if(amode == ACCOUNT_TRADE_MODE_DEMO && !InpAllowDemo) return INIT_FAILED;
      if(amode == ACCOUNT_TRADE_MODE_REAL && !InpAllowLive)
      { Print("[YECBAUTO2] Tai khoan REAL dang khoa an toan (InpAllowLive=false)."); return INIT_FAILED; }
      if(amode != ACCOUNT_TRADE_MODE_DEMO && amode != ACCOUNT_TRADE_MODE_REAL) return INIT_FAILED;
   }
   if(AccountInfoInteger(ACCOUNT_MARGIN_MODE) != ACCOUNT_MARGIN_MODE_RETAIL_HEDGING ||
      AccountInfoString(ACCOUNT_CURRENCY) != "USD")
   { Print("[YECBAUTO2] Yeu cau tai khoan USD dang Hedging."); return INIT_FAILED; }

   string up = _Symbol; StringToUpper(up);
   if(StringFind(up, "EURUSD") != 0)
   { PrintFormat("[YECBAUTO2] Hay gan EA vao bieu do EURUSD / EURUSDm. Hien tai: %s", _Symbol); return INIT_FAILED; }
   g_sym = _Symbol;
   if(!SymbolSelect(g_sym, true)) return INIT_FAILED;
   if(SymbolInfoString(g_sym, SYMBOL_CURRENCY_BASE) != "EUR" || SymbolInfoString(g_sym, SYMBOL_CURRENCY_PROFIT) != "USD")
      return INIT_FAILED;

   if(!g_isTester)
   {
      long off = (long)TimeTradeServer() - (long)TimeGMT();
      g_tzWarn = (MathAbs(off) > 900);
      if(g_tzWarn && amode == ACCOUNT_TRADE_MODE_REAL) return INIT_FAILED;
   }

   if(InpMode == MODE_SAFE)
   { g_leverage = 5.5; g_modeName = "An toan (5.5x)"; }
   else if(InpMode == MODE_GROWTH)
   { g_leverage = 8.0; g_modeName = "Loi nhuan cao (8.0x)"; }
   else
   { g_leverage = 7.0; g_modeName = "Can bang - Khuyen dung (7.0x)"; }

   g_digits   = (int)SymbolInfoInteger(g_sym, SYMBOL_DIGITS);
   g_point    = SymbolInfoDouble(g_sym, SYMBOL_POINT);
   g_pipSize  = (g_digits == 3 || g_digits == 5) ? g_point * 10.0 : g_point;
   g_contract = SymbolInfoDouble(g_sym, SYMBOL_TRADE_CONTRACT_SIZE);
   g_lotMin   = SymbolInfoDouble(g_sym, SYMBOL_VOLUME_MIN);
   g_lotStep  = SymbolInfoDouble(g_sym, SYMBOL_VOLUME_STEP);
   g_lotMax   = SymbolInfoDouble(g_sym, SYMBOL_VOLUME_MAX);
   g_filling  = PickFilling(g_sym);
   g_lotDigits = 0;
   while(g_lotDigits < 8 && MathAbs(g_lotStep - NormalizeDouble(g_lotStep, g_lotDigits)) > 1e-10) g_lotDigits++;
   if(g_point <= 0.0 || g_contract <= 0.0 || g_lotStep <= 0.0 || g_lotMin <= 0.0) return INIT_FAILED;

   g_stateKey = "YECBAUTO2." + (string)AccountInfoInteger(ACCOUNT_LOGIN) + "." + (string)CFG_MAGIC;
   g_peakEquity = AccountInfoDouble(ACCOUNT_EQUITY);
   g_lastDate = 0;
   if(!g_isTester)
   {
      datetime now = TimeTradeServer();
      if(now <= 0 || !HistorySelect(now - 3 * 86400, now)) return INIT_FAILED;
      g_peakEquity = MathMax(g_peakEquity, GlobalVariableGet(g_stateKey + ".peak"));
      g_ddHalted   = GlobalVariableGet(g_stateKey + ".halt") > 0.0;
      g_lastDate   = (int)GlobalVariableGet(g_stateKey + ".last");
      for(int i = HistoryDealsTotal() - 1; i >= 0; i--)
      {
         ulong deal = HistoryDealGetTicket(i);
         if(deal == 0 || HistoryDealGetString(deal, DEAL_SYMBOL) != g_sym ||
            HistoryDealGetInteger(deal, DEAL_ENTRY) != DEAL_ENTRY_IN) continue;
         if((ulong)HistoryDealGetInteger(deal, DEAL_MAGIC) != CFG_MAGIC) continue;
         int day = CetDate((datetime)HistoryDealGetInteger(deal, DEAL_TIME) - CFG_SERVER_UTC_OFFSET * 3600);
         if(day > g_lastDate) g_lastDate = day;
      }
      if(GlobalVariableSet(g_stateKey + ".peak", g_peakEquity) == 0) return INIT_FAILED;
   }

   g_trade.SetAsyncMode(false);
   g_tradeEvents = 0;
   string path = StringFormat("YoogiECBAuto\\Events-v2-%I64d-M%d.csv", AccountInfoInteger(ACCOUNT_LOGIN), (int)InpMode);
   g_csvHandle = FileOpen(path, FILE_READ | FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_COMMON | FILE_SHARE_READ);
   if(g_csvHandle != INVALID_HANDLE)
   {
      if(g_isTester || FileSize(g_csvHandle) == 0)
         FileWrite(g_csvHandle, "cet_date,symbol,event,utc_time,volume,sig_px,fill_px,slip_bps,spread_pips,balance,equity,note");
      else
         FileSeek(g_csvHandle, 0, SEEK_END);
   }

   if(!EventSetTimer(1)) return INIT_FAILED;
   g_lastPanel = 0;
   datetime now = g_isTester ? TimeCurrent() : TimeTradeServer();
   UpdatePanel(now, now - CFG_SERVER_UTC_OFFSET * 3600);
   PrintFormat("[YECBAUTO2] Khoi dong! Mode=%s | Sym=%s | SL=%.1f%% | vol20>vol60 + noNFP", g_modeName, g_sym, CFG_HARD_STOP_PCT);
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   EventKillTimer();
   if(!g_isTester) Comment("");
   if(g_csvHandle != INVALID_HANDLE) { FileClose(g_csvHandle); g_csvHandle = INVALID_HANDLE; }
   PrintFormat("[YECBAUTO2] Deinit reason=%d events=%d final_eq=%.2f", reason, g_tradeEvents, AccountInfoDouble(ACCOUNT_EQUITY));
}

void OnTradeTransaction(const MqlTradeTransaction &tr, const MqlTradeRequest &req, const MqlTradeResult &res)
{
   if(tr.type != TRADE_TRANSACTION_DEAL_ADD || !HistoryDealSelect(tr.deal)) return;
   if(HistoryDealGetString(tr.deal, DEAL_SYMBOL) != g_sym ||
      (ulong)HistoryDealGetInteger(tr.deal, DEAL_MAGIC) != CFG_MAGIC) return;
   if(HistoryDealGetInteger(tr.deal, DEAL_REASON) != DEAL_REASON_SL) return;
   int d = CetDate((datetime)HistoryDealGetInteger(tr.deal, DEAL_TIME) - CFG_SERVER_UTC_OFFSET * 3600);
   double stop = HistoryDealGetDouble(tr.deal, DEAL_SL);
   double fill = HistoryDealGetDouble(tr.deal, DEAL_PRICE);
   LogCsv(d, "SERVER_SL", HistoryDealGetDouble(tr.deal, DEAL_VOLUME), stop, fill,
          SlipBps(true, stop, fill), 0.0, StringFormat("deal=%I64u", tr.deal));
}

void OnTick()  { ProcessAll(); }
void OnTimer() { ProcessAll(); }
//+------------------------------------------------------------------+
