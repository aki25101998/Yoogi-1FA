//+------------------------------------------------------------------+
//|                                            YoogiGotobiAuto.mq5   |
//|  Yoogi Gotobi Auto v1.00 (built on audited core v2.03)           |
//|  Plug-and-play USDJPY + EURJPY Exact-Date Tokyo Gotobi Fix EA.   |
//|  NO martingale, NO DCA, NO grid. Swap-free G8 FX only.           |
//|  Default: Demo=true, Real=false (verify Demo 2-3 months first!)  |
//+------------------------------------------------------------------+
#property strict
#property version   "1.00"
#property description "Yoogi Gotobi Auto v1.00 - Cam vao USDJPYm & bam chay (loi v2.03 da kiem toan)"
#property description "Khong DCA / martingale / grid. Tu dong nhan dien cap tien & kiem soat DD 28%."
#property description "Mac dinh chi cho phep Tester va Demo. Giu InpAllowLive=false den khi Demo dat."

#include <Trade\Trade.mqh>

//--- CHI 3 THONG SO DON GIAN CHO NGUOI DUNG PHO THONG
enum ENUM_YOOGI_MODE
{
   MODE_BALANCED = 0, // Can bang - Khuyen dung (U5+E5 / L2 5x, tran rui ro mo hinh 28%)
   MODE_SAFE     = 1, // An toan hon (U4+E4 / L2 6x, DD lich su thap hon)
   MODE_GROWTH   = 2  // Uu tien loi nhuan cao (U6+E6 / L2 4x, van giu tran rui ro 28%)
};

input ENUM_YOOGI_MODE InpMode      = MODE_BALANCED; // Che do rui ro (mac dinh: Can bang)
input bool            InpAllowDemo = true;          // Cho phep chay tren tai khoan Demo (khuyen nghi test 2-3 thang)
input bool            InpAllowLive = false;         // Cho phep chay tien that (GIU false cho den khi Demo dat!)

//--- Hang so ky thuat da kiem dinh (co dinh de tranh nham lan thong so)
const int    CFG_SERVER_UTC_OFFSET = 0;       // Exness MT5 = UTC+0 (khong DST)
const bool   CFG_EXACT_DATE_ONLY   = true;    // Chi danh dung ngay 5,10,15,20,25,30 (bo Fri-Shift)
const bool   CFG_L1_SKIP_DAY30     = true;    // Bo L1 ngay 30 (tai can doi ban USD cuoi thang)
const bool   CFG_L2_SKIP_DAY30     = false;   // Giu L2 ngay 30
const bool   CFG_BANK_YEAR_END     = true;    // Bo 24-26/12, 31/12, 01-03/01 (nghi le / gian spread)
const int    CFG_L1_ENTRY_H_JST    = 0;       // 00:00 JST (= 22:00 gio VN toi hom truoc)
const int    CFG_L1_ENTRY_WIN_SEC  = 300;     // Cua so thu khop L1 (5 phut)
const int    CFG_FLIP_OFFSET_SEC   = -15;     // 09:54:45 JST (= 07:54:45 gio VN)
const int    CFG_L2_ENTRY_WIN_SEC  = 60;      // Cua so thu khop L2 (1 phut)
const int    CFG_L2_PRE_H_JST      = 8;       // 08:00 JST do xung luc truoc fix
const int    CFG_L2_EXIT_H_JST     = 10;      // 10:30 JST (= 08:30 gio VN)
const int    CFG_L2_EXIT_M_JST     = 30;
const double CFG_HARD_STOP_PCT     = 1.5;     // Cat lo cung broker-side 1.5%
const double CFG_MAX_SPREAD_UJ     = 4.0;     // Spread toi da de MO lenh USDJPY (pip)
const double CFG_MAX_SPREAD_EJ     = 5.0;     // Spread toi da de MO lenh EURJPY (pip)
const double CFG_MAX_MARGIN_PCT    = 80.0;    // Tran margin tong toi da (% equity)
const double CFG_DD_HALT_PCT       = 25.0;    // Dung han neu DD equity thuc te cham 25%
const double CFG_TAIL_BUDGET_PCT   = 28.0;    // Tran lo mo hinh tu dinh (2 SL L1 + gap L2 3%)
const double CFG_SHORT_GAP_PCT     = 3.0;     // Gia dinh gap nguoc BoJ 3% tren L2
const int    CFG_DEVIATION_PTS     = 20;      // Do lech gia toi da (points)
const ulong  CFG_MAGIC_BASE        = 202612240;

struct SymState
{
   string   sym;
   bool     enabled;
   bool     is_usd_base;
   int      digits;
   double   point;
   double   pip_size;
   double   contract;
   double   lot_min;
   double   lot_step;
   double   lot_max;
   int      lot_digits;
   double   max_spread_pips;
   double   l1_lev;
   bool     l2_enable;
   double   l2_lev_neg;
   double   l2_lev_pos;
   ulong    magic_l1;
   ulong    magic_l2;
   ENUM_ORDER_TYPE_FILLING filling;
   int      last_l1_date;
   int      last_l2_date;
   int      pre_date;
   double   pre_mid;
   long     last_entry_quote;
   datetime last_entry_attempt;
   datetime last_close_second;
};

SymState g_uj, g_ej;
CTrade   g_trade;
double   g_peakEquity   = 0.0;
bool     g_ddHalted     = false;
int      g_csvHandle    = INVALID_HANDLE;
int      g_tradeEvents  = 0;
bool     g_isTester     = false;
string   g_stateKey;
double   g_longStress   = 0.0;
double   g_shortStress  = 0.0;
int      g_budgetDate   = 0;
double   g_cycleCapital = -1.0;
datetime g_lastPanel    = 0;
string   g_modeName     = "Can bang";
bool     g_tzWarn       = false;

double SizingEquity()
{
   return AccountInfoDouble(ACCOUNT_EQUITY);
}

int DateKey(const MqlDateTime &dt)
{
   return dt.year * 10000 + dt.mon * 100 + dt.day;
}

bool IsGotobiNum(const int d, const bool skip30)
{
   if(d == 5 || d == 10 || d == 15 || d == 20 || d == 25)
      return true;
   if(d == 30 && !skip30)
      return true;
   return false;
}

bool IsGotobiDay(const MqlDateTime &jst, const bool skip30)
{
   if(jst.day_of_week < 1 || jst.day_of_week > 5)
      return false;
   if(CFG_BANK_YEAR_END &&
      ((jst.mon == 12 && ((jst.day >= 24 && jst.day <= 26) || jst.day == 31)) ||
       (jst.mon == 1 && jst.day <= 3)))
      return false;
   return IsGotobiNum(jst.day, skip30);
}

ENUM_ORDER_TYPE_FILLING PickFilling(const string sym)
{
   long fm = SymbolInfoInteger(sym, SYMBOL_FILLING_MODE);
   if((fm & SYMBOL_FILLING_FOK) == SYMBOL_FILLING_FOK)
      return ORDER_FILLING_FOK;
   if((fm & SYMBOL_FILLING_IOC) == SYMBOL_FILLING_IOC)
      return ORDER_FILLING_IOC;
   return ORDER_FILLING_RETURN;
}

double FloorLots(const SymState &st, const double lots)
{
   if(lots < st.lot_min) return 0.0;
   double steps = MathFloor((lots + 1e-9) / st.lot_step);
   return NormalizeDouble(steps * st.lot_step, st.lot_digits);
}

double OrderVolumeLimit(const SymState &st, const datetime now)
{
   double maximum = SymbolInfoDouble(st.sym, SYMBOL_VOLUME_MAX);
   int utc_hour = (int)(((long)now - CFG_SERVER_UTC_OFFSET * 3600) % 86400) / 3600;
   bool night = utc_hour < 7 || utc_hour >= 21;
   double session_max = st.is_usd_base ? (night ? 200.0 : 300.0) : (night ? 60.0 : 200.0);
   return MathMin(maximum, session_max);
}

int TokyoDate(const datetime server_time)
{
   MqlDateTime t;
   TimeToStruct(server_time + (9 - CFG_SERVER_UTC_OFFSET) * 3600, t);
   return DateKey(t);
}

bool FreshTick(const string symbol, const datetime now, MqlTick &tick)
{
   return SymbolInfoTick(symbol, tick) && tick.bid > 0.0 && tick.ask >= tick.bid &&
          tick.time <= now && tick.time >= now - 5;
}

bool OwnsMagic(const SymState &st, const ulong magic)
{
   return magic == st.magic_l1 || magic == st.magic_l2;
}

void MarkEntry(SymState &st, const ulong magic, const int date)
{
   if(magic == st.magic_l1) st.last_l1_date = date;
   else st.last_l2_date = date;
   if(!g_isTester)
   {
      GlobalVariableSet(g_stateKey + "." + (string)magic, date);
      GlobalVariablesFlush();
   }
}

int CountOpen(const string sym, const ulong magic)
{
   int c = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) == sym &&
         (ulong)PositionGetInteger(POSITION_MAGIC) == magic)
         c++;
   }
   return c;
}

void LogCsv(const int tky_date, const string sym, const string leg, const string ev,
            const double vol, const double sig_px, const double fill_px,
            const double slip_bps, const double sp_pips, const string note)
{
   if(g_csvHandle == INVALID_HANDLE) return;
   datetime utc = TimeCurrent() - CFG_SERVER_UTC_OFFSET * 3600;
   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   double bal = AccountInfoDouble(ACCOUNT_BALANCE);
   FileWrite(g_csvHandle, StringFormat("%d,%s,%s,%s,%s,%.2f,%.3f,%.3f,%.3f,%.2f,%.2f,%.2f,%s",
             tky_date, sym, leg, ev, TimeToString(utc, TIME_DATE|TIME_SECONDS),
             vol, sig_px, fill_px, slip_bps, sp_pips, bal, eq, note));
   if(!g_isTester) FileFlush(g_csvHandle);
}

double HardStop(const SymState &st, const bool buy, const double price)
{
   return NormalizeDouble(price * (1.0 + (buy ? -1.0 : 1.0) * CFG_HARD_STOP_PCT / 100.0), st.digits);
}

double SlippageBps(const bool buy, const double quote, const double fill)
{
   return (quote > 0.0 && fill > 0.0) ? (buy ? fill - quote : quote - fill) / quote * 10000.0 : 0.0;
}

void CloseTicket(const SymState &st, const ulong magic, const ulong ticket, const bool buy,
                 const double volume, const MqlTick &tick, const int date, const datetime now,
                 const string leg, const string reason)
{
   MqlTradeRequest request = {};
   MqlTradeResult result = {};
   request.action = TRADE_ACTION_DEAL;
   request.symbol = st.sym;
   request.position = ticket;
   request.magic = magic;
   request.type = buy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
   request.type_filling = st.filling;
   request.volume = FloorLots(st, MathMin(volume, OrderVolumeLimit(st, now)));
   if(request.volume <= 0.0) return;
   if(volume - request.volume > 1e-8 && volume - request.volume < st.lot_min - 1e-8)
      request.volume = FloorLots(st, volume - st.lot_min);
   if(request.volume <= 0.0) return;
   request.price = buy ? tick.ask : tick.bid;
   request.deviation = CFG_DEVIATION_PTS;
   bool sent = OrderSend(request, result);
   bool filled = sent && (result.retcode == TRADE_RETCODE_DONE || result.retcode == TRADE_RETCODE_DONE_PARTIAL)
                 && result.volume > 0.0 && result.price > 0.0;
   LogCsv(date, st.sym, leg, filled ? "CLOSE" : "CLOSE_FAIL", filled ? result.volume : request.volume,
          request.price, result.price, SlippageBps(buy, request.price, result.price),
          (tick.ask - tick.bid) / st.pip_size,
          StringFormat("%s|rc=%u|ticket=%I64u", reason, result.retcode, ticket));
}

bool ProcessCloses(SymState &st, const int date, const int sod, const datetime now,
                   const int flip_sec, const int l2_exit_sec)
{
   if(st.contract <= 0.0 || PositionsTotal() == 0) return false;
   bool overdue = false;
   bool can_close = (st.last_close_second != now);
   MqlTick tick;
   bool valid_tick = FreshTick(st.sym, now, tick);
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) != st.sym) continue;
      ulong magic = (ulong)PositionGetInteger(POSITION_MAGIC);
      if(!OwnsMagic(st, magic)) continue;
      bool l1 = (magic == st.magic_l1);
      string leg = l1 ? "L1" : "L2";
      bool long_pos = PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY;
      int open_date = TokyoDate((datetime)PositionGetInteger(POSITION_TIME));
      double stop = HardStop(st, long_pos, PositionGetDouble(POSITION_PRICE_OPEN));
      double installed = PositionGetDouble(POSITION_SL);
      string reason = "";
      if(g_ddHalted) reason = "DD_GUARD";
      else if(date != open_date || sod >= (l1 ? flip_sec : l2_exit_sec)) reason = "TIME";
      else if(valid_tick && stop > 0.0)
      {
         bool breached = long_pos ? tick.bid <= stop : tick.ask >= stop;
         bool weaker = installed <= 0.0 || (long_pos ? installed < stop : installed > stop);
         if(breached) reason = "HARD_STOP";
         else if(weaker && can_close)
         {
            st.last_close_second = now;
            bool modified = g_trade.PositionModify(ticket, stop, PositionGetDouble(POSITION_TP));
            if(!modified || g_trade.ResultRetcode() != TRADE_RETCODE_DONE)
               reason = "SL_REPAIR_FAILED";
         }
      }
      if(reason == "")
      {
         if(stop > 0.0 && installed <= 0.0 && !valid_tick) overdue = true;
         continue;
      }
      datetime due = now - (sod - (l1 ? flip_sec : l2_exit_sec));
      if(valid_tick && can_close && (reason != "TIME" || date != open_date || tick.time >= due))
      {
         st.last_close_second = now;
         CloseTicket(st, magic, ticket, !long_pos, PositionGetDouble(POSITION_VOLUME), tick, date, now, leg, reason);
      }
      if(PositionSelectByTicket(ticket)) overdue = true;
   }
   return overdue;
}

bool GetLotUsdNotional(const SymState &st, const double sym_mid, const datetime now, double &lot_usd)
{
   if(st.is_usd_base)
   {
      lot_usd = st.contract;
      return true;
   }
   MqlTick ujt;
   if(FreshTick(g_uj.sym, now, ujt))
   {
      double uj_mid = 0.5 * (ujt.bid + ujt.ask);
      lot_usd = st.contract * (sym_mid / uj_mid);
      return (lot_usd > 1000.0);
   }
   return false;
}

double RiskCapital(const int date, const bool l1, const double equity, const double base, string &diagnostics)
{
   string key = g_stateKey + ".cap." + (string)date;
   if(date != g_budgetDate)
   {
      g_budgetDate = date;
      g_cycleCapital = -1.0;
      if(!g_isTester && GlobalVariableCheck(key))
         g_cycleCapital = GlobalVariableGet(key);
   }
   double loss_per_dollar = g_shortStress + (l1 ? g_longStress : 0.0);
   if(loss_per_dollar <= 0.0) return 0.0;
   double peak = MathMax(g_peakEquity, equity);
   double loss_room = MathMax(0.0, equity - peak * (1.0 - CFG_TAIL_BUDGET_PCT / 100.0));
   double capital = MathMin(base, loss_room / loss_per_dollar);
   if(g_cycleCapital >= 0.0)
      capital = MathMin(capital, g_cycleCapital);
   if(capital != g_cycleCapital)
   {
      if(!g_isTester)
      {
         if(GlobalVariableSet(key, capital) == 0) return 0.0;
         GlobalVariablesFlush();
      }
      g_cycleCapital = capital;
   }
   double modeled_dd = 100.0 * (1.0 - (equity - capital * loss_per_dollar) / peak);
   diagnostics = StringFormat("|cap=%.2f|eq=%.2f|peak=%.2f|modeled_dd=%.5f", capital, equity, peak, modeled_dd);
   return capital;
}

bool OpenScaled(SymState &st, const ulong magic, const string leg, const int dir,
                const double leverage, const int tky_date, const string note,
                const datetime now, const datetime start, const datetime deadline)
{
   if(leverage <= 0.0 || g_ddHalted) return false;
   MqlTick tick;
   if(!FreshTick(st.sym, now, tick) || tick.time < start || tick.time_msc == st.last_entry_quote ||
      st.last_entry_attempt == now)
      return false;
   double sp_pips = (tick.ask - tick.bid) / st.pip_size;
   if(sp_pips > st.max_spread_pips)
      return false;

   double eq = SizingEquity();
   if(eq <= 0.0) return false;

   double sym_mid = 0.5 * (tick.bid + tick.ask);
   double lot_usd = 0.0;
   if(!GetLotUsdNotional(st, sym_mid, now, lot_usd))
      return false;

   string diagnostics;
   double ref_eq = RiskCapital(tky_date, dir > 0, eq, eq, diagnostics);
   double remaining = FloorLots(st, ref_eq * leverage / lot_usd);
   bool buy = dir > 0;
   bool locked = false;
   st.last_entry_quote = tick.time_msc;
   st.last_entry_attempt = now;
   for(int part = 0; remaining >= st.lot_min - 1e-9 && part < 20; part++)
   {
      datetime request_now = g_isTester ? TimeCurrent() : TimeTradeServer();
      if(request_now >= deadline || !FreshTick(st.sym, request_now, tick)) break;
      sp_pips = (tick.ask - tick.bid) / st.pip_size;
      if(sp_pips > st.max_spread_pips) break;
      MqlTradeRequest request = {};
      MqlTradeCheckResult check = {};
      MqlTradeResult result = {};
      request.action = TRADE_ACTION_DEAL;
      request.symbol = st.sym;
      request.magic = magic;
      request.type = buy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
      request.price = buy ? tick.ask : tick.bid;
      request.sl = HardStop(st, buy, request.price);
      request.type_filling = st.filling;
      request.deviation = CFG_DEVIATION_PTS;
      request.comment = StringFormat("YG_%s_%d", leg, tky_date);
      double margin = 0.0;
      if(!OrderCalcMargin(request.type, st.sym, 1.0, request.price, margin) || margin <= 0.0)
         break;
      double budget = AccountInfoDouble(ACCOUNT_EQUITY) * CFG_MAX_MARGIN_PCT / 100.0
                      - AccountInfoDouble(ACCOUNT_MARGIN);
      budget = MathMin(budget, AccountInfoDouble(ACCOUNT_MARGIN_FREE));
      request.volume = FloorLots(st, MathMin(MathMin(remaining, OrderVolumeLimit(st, request_now)), budget / margin));
      if(request.volume <= 0.0) break;
      if(!OrderCheck(request, check) || check.equity <= 0.0 || check.margin_free < 0.0 ||
         check.margin > check.equity * CFG_MAX_MARGIN_PCT / 100.0)
      {
         LogCsv(tky_date, st.sym, leg, "CHECK_FAIL", request.volume, request.price, 0.0, 0.0,
                sp_pips, StringFormat("rc=%u|margin=%.2f|free=%.2f", check.retcode, check.margin, check.margin_free));
         break;
      }
      bool sent = OrderSend(request, result);
      uint rc = result.retcode;
      if(sent && (rc == TRADE_RETCODE_DONE || rc == TRADE_RETCODE_DONE_PARTIAL) && result.volume > 0.0)
      {
         if(!locked) MarkEntry(st, magic, tky_date);
         locked = true;
         remaining -= result.volume;
         g_tradeEvents++;
         LogCsv(tky_date, st.sym, leg, buy ? "OPEN_BUY" : "OPEN_SELL", result.volume, request.price,
                result.price, SlippageBps(buy, request.price, result.price), sp_pips,
                StringFormat("%s%s|rc=%u|deal=%I64u", note, diagnostics, rc, result.deal));
         if(rc == TRADE_RETCODE_DONE_PARTIAL) break;
      }
      else
      {
         if(rc == TRADE_RETCODE_PLACED || rc == TRADE_RETCODE_TIMEOUT || rc == TRADE_RETCODE_CONNECTION ||
            rc == TRADE_RETCODE_DONE || rc == TRADE_RETCODE_DONE_PARTIAL)
         {
            MarkEntry(st, magic, tky_date);
            locked = true;
         }
         LogCsv(tky_date, st.sym, leg, "OPEN_FAIL", request.volume, request.price, 0.0, 0.0,
                sp_pips, StringFormat("rc=%u|order=%I64u", rc, result.order));
         break;
      }
   }
   if(locked && remaining >= st.lot_min - 1e-9)
      LogCsv(tky_date, st.sym, leg, "UNFILLED", remaining, 0.0, 0.0, 0.0, 0.0, note);
   return locked;
}

void UpdatePreFixRef(SymState &st, const int tky_date, const int sod, const int pre_sec, const datetime now)
{
   if(st.pre_date == tky_date && st.pre_mid > 0.0) return;
   if(sod < pre_sec) return;
   ulong start = (ulong)(now - (sod - pre_sec)) * 1000;
   ulong end = (ulong)MathMin((double)(start + 120000), (double)now * 1000);
   MqlTick ticks[];
   int count = CopyTicksRange(st.sym, ticks, COPY_TICKS_INFO, start, end);
   for(int i = 0; i < count; i++)
   {
      if(ticks[i].bid > 0.0 && ticks[i].ask >= ticks[i].bid)
      {
         st.pre_mid = 0.5 * (ticks[i].bid + ticks[i].ask);
         st.pre_date = tky_date;
         break;
      }
   }
}

void ProcessSymbol(SymState &st, const MqlDateTime &dt, const int tky_date, const int sod,
                   const int l1_entry_sec, const int pre_sec, const int flip_sec, const datetime now)
{
   if(!st.enabled || g_ddHalted) return;
   bool is_got_l1 = IsGotobiDay(dt, CFG_L1_SKIP_DAY30);
   bool is_got_l2 = IsGotobiDay(dt, CFG_L2_SKIP_DAY30);

   if(is_got_l1 && st.l1_lev > 0.0 && tky_date != st.last_l1_date &&
      dt.day_of_week >= 2 && dt.day_of_week <= 5 &&
      sod >= l1_entry_sec && sod < l1_entry_sec + CFG_L1_ENTRY_WIN_SEC)
   {
      if(CountOpen(st.sym, st.magic_l1) == 0)
      {
         datetime start = now - (sod - l1_entry_sec);
         OpenScaled(st, st.magic_l1, "L1", +1, st.l1_lev, tky_date, "OK",
                    now, start, start + CFG_L1_ENTRY_WIN_SEC);
      }
   }

   if(is_got_l2 && st.l2_enable && tky_date != st.last_l2_date &&
      sod >= flip_sec && sod < flip_sec + CFG_L2_ENTRY_WIN_SEC)
   {
      if(CountOpen(st.sym, st.magic_l1) == 0 && CountOpen(st.sym, st.magic_l2) == 0)
      {
         datetime start = now - (sod - flip_sec);
         MqlTick tk;
         if(!FreshTick(st.sym, now, tk) || tk.time < start || tk.time_msc == st.last_entry_quote) return;
         UpdatePreFixRef(st, tky_date, sod, pre_sec, now);
         if(st.pre_date == tky_date && st.pre_mid > 0.0)
         {
            double cur_mid = 0.5 * (tk.bid + tk.ask);
            double pre_bp = (cur_mid - st.pre_mid) / st.pre_mid * 10000.0;
            if(pre_bp < 0.0)
            {
               OpenScaled(st, st.magic_l2, "L2", -1, st.l2_lev_neg, tky_date,
                          StringFormat("PRE_NEG:%.1f", pre_bp), now, start, start + CFG_L2_ENTRY_WIN_SEC);
            }
            else
            {
               MarkEntry(st, st.magic_l2, tky_date);
               LogCsv(tky_date, st.sym, "L2", "SKIP_PRE", 0.0, cur_mid, 0.0, 0.0,
                      (tk.ask - tk.bid) / st.pip_size, StringFormat("PRE_POS:%.1f", pre_bp));
            }
         }
         else
         {
            st.last_entry_quote = tk.time_msc;
            if(sod == flip_sec || sod == flip_sec + CFG_L2_ENTRY_WIN_SEC - 1)
               LogCsv(tky_date, st.sym, "L2", "PRE_MISS", 0.0, 0.0, 0.0, 0.0, 0.0, "missing tick reference");
         }
      }
   }
}

string NextGotobiText(const datetime utc_now)
{
   datetime jst = utc_now + 9 * 3600;
   for(int d = 0; d <= 15; d++)
   {
      MqlDateTime m;
      TimeToStruct(jst + d * 86400, m);
      if(IsGotobiDay(m, false))
      {
         bool l1_ok = IsGotobiDay(m, CFG_L1_SKIP_DAY30) && m.day_of_week >= 2 && m.day_of_week <= 5;
         return StringFormat("%02d/%02d/%04d (%s)", m.day, m.mon, m.year,
                             l1_ok ? "L1+L2: 22:00 dem truoc / 07:54:45 / 08:30 VN" : "Chi L2: 07:54:45 / 08:30 VN");
      }
   }
   return "Chua xac dinh";
}

void UpdatePanel(const datetime now)
{
   if(g_isTester || (now - g_lastPanel < 15 && g_lastPanel != 0)) return;
   g_lastPanel = now;
   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   double dd = (g_peakEquity > 0.0) ? MathMax(0.0, (1.0 - eq / g_peakEquity) * 100.0) : 0.0;
   ENUM_ACCOUNT_TRADE_MODE am = (ENUM_ACCOUNT_TRADE_MODE)AccountInfoInteger(ACCOUNT_TRADE_MODE);
   string acc_str = (am == ACCOUNT_TRADE_MODE_DEMO) ? "DEMO" : "REAL";
   string tz_line = g_tzWarn ? "\nCANH BAO: Gio server KHAC UTC+0! Hay kiem tra lai san!" : "";
   string status = g_ddHalted ? "DA DUNG (cham nguong DD 25%)" :
                   (TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) ? "DANG CHAY BINH THUONG" : "CHUA BAT ALGO TRADING!");
   Comment(StringFormat(
      "=== YOOGI GOTOBI AUTO v1.00 (Loi v2.03) ===\n"
      "Tai khoan: %s | Trang thai: %s\n"
      "Che do: %s | Tran rui ro mo hinh: 28%%\n"
      "Cap giao dich: %s + %s (swap_long=0)\n"
      "Dinh von: %.2f USD | Hien tai: %.2f USD | DD: %.2f%% / 25%%\n"
      "Ngay Gotobi tiep theo: %s\n"
      "Luu y: Ket qua backtest khong bao dam loi nhuan tuong lai.%s",
      acc_str, status, g_modeName, g_uj.sym, g_ej.sym,
      g_peakEquity, eq, dd, NextGotobiText(now), tz_line
   ));
}

void ProcessAll()
{
   if(!g_ddHalted)
   {
      double eq = SizingEquity();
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
         PrintFormat("[YGAUTO] DD guard halted! eq=%.2f peak=%.2f", eq, g_peakEquity);
      }
   }

   datetime now = g_isTester ? TimeCurrent() : TimeTradeServer();
   if(now <= 0) return;
   UpdatePanel(now);

   datetime jst = now + (9 - CFG_SERVER_UTC_OFFSET) * 3600;
   int sod = (int)(jst % 86400);
   int l1_entry_sec = CFG_L1_ENTRY_H_JST * 3600;
   int flip_sec     = 9 * 3600 + 55 * 60 + CFG_FLIP_OFFSET_SEC;
   bool entry_window = (sod >= l1_entry_sec && sod < l1_entry_sec + CFG_L1_ENTRY_WIN_SEC) ||
                       (sod >= flip_sec && sod < flip_sec + CFG_L2_ENTRY_WIN_SEC);
   if(PositionsTotal() == 0 && OrdersTotal() == 0 && !entry_window) return;

   MqlDateTime dt;
   TimeToStruct(jst, dt);
   int tky_date    = DateKey(dt);
   int pre_sec     = CFG_L2_PRE_H_JST * 3600;
   int l2_exit_sec = CFG_L2_EXIT_H_JST * 3600 + CFG_L2_EXIT_M_JST * 60;

   bool uj_overdue = ProcessCloses(g_uj, tky_date, sod, now, flip_sec, l2_exit_sec);
   bool ej_overdue = ProcessCloses(g_ej, tky_date, sod, now, flip_sec, l2_exit_sec);
   if(g_ddHalted || uj_overdue || ej_overdue || !entry_window) return;

   for(int i = OrdersTotal() - 1; i >= 0; i--)
   {
      if(OrderGetTicket(i) == 0) continue;
      string sym = OrderGetString(ORDER_SYMBOL);
      ulong magic = (ulong)OrderGetInteger(ORDER_MAGIC);
      if((sym == g_uj.sym && OwnsMagic(g_uj, magic)) || (sym == g_ej.sym && OwnsMagic(g_ej, magic)))
         return;
   }
   ProcessSymbol(g_uj, dt, tky_date, sod, l1_entry_sec, pre_sec, flip_sec, now);
   ProcessSymbol(g_ej, dt, tky_date, sod, l1_entry_sec, pre_sec, flip_sec, now);
}

bool DetectSymbols(string &sym_uj, string &sym_ej)
{
   string up = _Symbol;
   StringToUpper(up);
   if(StringFind(up, "USDJPY") == 0 || StringFind(up, "EURJPY") == 0)
   {
      string suffix = StringSubstr(_Symbol, 6);
      sym_uj = "USDJPY" + suffix;
      sym_ej = "EURJPY" + suffix;
      return true;
   }
   PrintFormat("[YGAUTO] Hay gan EA vao bieu do USDJPY (hoac USDJPYm / EURJPYm). Symbol hien tai: %s", _Symbol);
   return false;
}

bool InitSym(SymState &st, const string sym, const bool is_usd_base, const double max_sp,
             const double l1_lev, const bool l2_en, const double l2_neg, const ulong m1, const ulong m2)
{
   st.sym = sym;
   st.enabled = true;
   st.is_usd_base = is_usd_base;
   st.max_spread_pips = max_sp;
   st.l1_lev = l1_lev;
   st.l2_enable = l2_en;
   st.l2_lev_neg = l2_neg;
   st.l2_lev_pos = 0.0;
   st.magic_l1 = m1;
   st.magic_l2 = m2;
   st.last_l1_date = 0;
   st.last_l2_date = 0;
   st.pre_date = 0;
   st.pre_mid = 0.0;
   st.lot_digits = 0;

   if(!SymbolSelect(sym, true))
   {
      PrintFormat("[YGAUTO] Khong tim thay symbol %s (err=%d). Hay kiem tra Market Watch.", sym, GetLastError());
      return false;
   }
   st.digits   = (int)SymbolInfoInteger(sym, SYMBOL_DIGITS);
   st.point    = SymbolInfoDouble(sym, SYMBOL_POINT);
   st.pip_size = (st.digits == 3 || st.digits == 5) ? st.point * 10.0 : st.point;
   st.contract = SymbolInfoDouble(sym, SYMBOL_TRADE_CONTRACT_SIZE);
   st.lot_min  = SymbolInfoDouble(sym, SYMBOL_VOLUME_MIN);
   st.lot_step = SymbolInfoDouble(sym, SYMBOL_VOLUME_STEP);
   st.lot_max  = SymbolInfoDouble(sym, SYMBOL_VOLUME_MAX);
   st.filling  = PickFilling(sym);
   ENUM_SYMBOL_CALC_MODE calc = (ENUM_SYMBOL_CALC_MODE)SymbolInfoInteger(sym, SYMBOL_TRADE_CALC_MODE);
   if(SymbolInfoString(sym, SYMBOL_CURRENCY_BASE) != (is_usd_base ? "USD" : "EUR") ||
      SymbolInfoString(sym, SYMBOL_CURRENCY_PROFIT) != "JPY" ||
      (calc != SYMBOL_CALC_MODE_FOREX && calc != SYMBOL_CALC_MODE_FOREX_NO_LEVERAGE) ||
      st.point <= 0.0 || st.contract <= 0.0 || st.lot_step <= 0.0 || st.lot_min <= 0.0 ||
      st.lot_max < st.lot_min ||
      (st.filling == ORDER_FILLING_RETURN && SymbolInfoInteger(sym, SYMBOL_TRADE_EXEMODE) == SYMBOL_TRADE_EXECUTION_MARKET))
   {
      PrintFormat("[YGAUTO] Thong so symbol %s khong hop le.", sym);
      return false;
   }
   while(st.lot_digits < 8 && MathAbs(st.lot_step - NormalizeDouble(st.lot_step, st.lot_digits)) > 1e-10)
      st.lot_digits++;
   if(g_isTester)
   {
      iTime(sym, PERIOD_M1, 0);
   }
   else
   {
      st.last_l1_date = (int)GlobalVariableGet(g_stateKey + "." + (string)m1);
      st.last_l2_date = (int)GlobalVariableGet(g_stateKey + "." + (string)m2);
      for(int i = HistoryDealsTotal() - 1; i >= 0; i--)
      {
         ulong deal = HistoryDealGetTicket(i);
         if(deal == 0 || HistoryDealGetString(deal, DEAL_SYMBOL) != sym ||
            HistoryDealGetInteger(deal, DEAL_ENTRY) != DEAL_ENTRY_IN) continue;
         ulong mg = (ulong)HistoryDealGetInteger(deal, DEAL_MAGIC);
         int day = TokyoDate((datetime)HistoryDealGetInteger(deal, DEAL_TIME));
         if(mg == m1 && day > st.last_l1_date) st.last_l1_date = day;
         if(mg == m2 && day > st.last_l2_date) st.last_l2_date = day;
      }
   }
   return true;
}

int OnInit()
{
   g_isTester = (bool)MQLInfoInteger(MQL_TESTER);
   ENUM_ACCOUNT_TRADE_MODE amode = (ENUM_ACCOUNT_TRADE_MODE)AccountInfoInteger(ACCOUNT_TRADE_MODE);
   if(!g_isTester)
   {
      if(amode == ACCOUNT_TRADE_MODE_DEMO && !InpAllowDemo)
      {
         Print("[YGAUTO] Demo dang bi tat (InpAllowDemo=false).");
         return INIT_FAILED;
      }
      if(amode == ACCOUNT_TRADE_MODE_REAL && !InpAllowLive)
      {
         Print("[YGAUTO] Tai khoan tien that dang duoc KHOA AN TOAN (InpAllowLive=false). Hay test Demo 2-3 thang truoc!");
         return INIT_FAILED;
      }
      if(amode != ACCOUNT_TRADE_MODE_DEMO && amode != ACCOUNT_TRADE_MODE_REAL)
         return INIT_FAILED;
   }
   if(AccountInfoInteger(ACCOUNT_MARGIN_MODE) != ACCOUNT_MARGIN_MODE_RETAIL_HEDGING ||
      AccountInfoString(ACCOUNT_CURRENCY) != "USD")
   {
      Print("[YGAUTO] Yeu cau tai khoan USD dang Hedging.");
      return INIT_FAILED;
   }

   string sym_uj = "", sym_ej = "";
   if(!DetectSymbols(sym_uj, sym_ej))
      return INIT_FAILED;

   // Kiem tra mui gio server (Exness = UTC+0)
   if(!g_isTester)
   {
      datetime srv = TimeTradeServer();
      datetime gmt = TimeGMT();
      long off = (long)srv - (long)gmt;
      g_tzWarn = (MathAbs(off) > 900);
      if(g_tzWarn)
      {
         PrintFormat("[YGAUTO] CANH BAO: Server-GMT = %+ld giay (EA thiet ke cho Exness UTC+0)!", off);
         if(amode == ACCOUNT_TRADE_MODE_REAL)
         {
            Print("[YGAUTO] Khoa khoi dong tren tai khoan REAL do mui gio server khac UTC+0.");
            return INIT_FAILED;
         }
      }
   }

   double l1_lev = 5.0, l2_lev = 5.0;
   if(InpMode == MODE_SAFE)
   {
      l1_lev = 4.0; l2_lev = 6.0; g_modeName = "An toan (U4+E4 / L2 6x)";
   }
   else if(InpMode == MODE_GROWTH)
   {
      l1_lev = 6.0; l2_lev = 4.0; g_modeName = "Loi nhuan cao (U6+E6 / L2 4x)";
   }
   else
   {
      l1_lev = 5.0; l2_lev = 5.0; g_modeName = "Can bang - Khuyen dung (U5+E5 / L2 5x)";
   }

   g_stateKey = "YGAUTO." + (string)AccountInfoInteger(ACCOUNT_LOGIN) + "." + (string)CFG_MAGIC_BASE;
   if(!g_isTester)
   {
      datetime now = TimeTradeServer();
      if(now <= 0 || !HistorySelect(now - 3 * 86400, now)) return INIT_FAILED;
   }
   if(!InitSym(g_uj, sym_uj, true,  CFG_MAX_SPREAD_UJ, l1_lev, true,  l2_lev, CFG_MAGIC_BASE + 1, CFG_MAGIC_BASE + 2))
      return INIT_FAILED;
   if(!InitSym(g_ej, sym_ej, false, CFG_MAX_SPREAD_EJ, l1_lev, false, 0.0,    CFG_MAGIC_BASE + 3, CFG_MAGIC_BASE + 4))
      return INIT_FAILED;

   const double cost_reserve = 0.0001;
   double stop_fraction = CFG_HARD_STOP_PCT / 100.0;
   g_longStress  = (2.0 * l1_lev) * (stop_fraction / (1.0 - stop_fraction) + cost_reserve);
   g_shortStress = l2_lev * (CFG_SHORT_GAP_PCT / 100.0 + cost_reserve);
   g_peakEquity  = SizingEquity();
   if(!g_isTester)
   {
      g_peakEquity = MathMax(g_peakEquity, GlobalVariableGet(g_stateKey + ".peak"));
      g_ddHalted   = GlobalVariableGet(g_stateKey + ".halt") > 0.0;
      if(GlobalVariableSet(g_stateKey + ".peak", g_peakEquity) == 0) return INIT_FAILED;
   }
   g_tradeEvents = 0;
   g_trade.SetAsyncMode(false);

   string path = StringFormat("YoogiGotobiAuto\\Events-%I64d-M%d.csv", AccountInfoInteger(ACCOUNT_LOGIN), (int)InpMode);
   g_csvHandle = FileOpen(path, FILE_READ | FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_COMMON | FILE_SHARE_READ);
   if(g_csvHandle != INVALID_HANDLE)
   {
      if(g_isTester || FileSize(g_csvHandle) == 0)
         FileWrite(g_csvHandle, "tky_date,symbol,leg,event,utc_time,volume,sig_px,fill_px,slip_bps,spread_pips,balance,equity,note");
      else
         FileSeek(g_csvHandle, 0, SEEK_END);
   }

   if(!EventSetTimer(1)) return INIT_FAILED;
   g_lastPanel = 0;
   UpdatePanel(g_isTester ? TimeCurrent() : TimeTradeServer());
   PrintFormat("[YGAUTO] Khoi dong thanh cong! Mode=%s | Pairs=%s+%s | SL=%.1f%% | TailBudget=%.0f%%",
               g_modeName, g_uj.sym, g_ej.sym, CFG_HARD_STOP_PCT, CFG_TAIL_BUDGET_PCT);
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   EventKillTimer();
   if(!g_isTester) Comment("");
   if(g_csvHandle != INVALID_HANDLE)
   {
      FileClose(g_csvHandle);
      g_csvHandle = INVALID_HANDLE;
   }
   PrintFormat("[YGAUTO] Deinit reason=%d events=%d final_eq=%.2f", reason, g_tradeEvents, AccountInfoDouble(ACCOUNT_EQUITY));
}

void OnTradeTransaction(const MqlTradeTransaction &transaction,
                        const MqlTradeRequest &request, const MqlTradeResult &result)
{
   if(transaction.type != TRADE_TRANSACTION_DEAL_ADD || !HistoryDealSelect(transaction.deal)) return;
   ulong magic = (ulong)HistoryDealGetInteger(transaction.deal, DEAL_MAGIC);
   string sym = HistoryDealGetString(transaction.deal, DEAL_SYMBOL);
   bool uj = sym == g_uj.sym && OwnsMagic(g_uj, magic);
   bool ej = sym == g_ej.sym && OwnsMagic(g_ej, magic);
   if(!uj && !ej) return;
   if(HistoryDealGetInteger(transaction.deal, DEAL_REASON) != DEAL_REASON_SL) return;
   string leg = (magic == g_uj.magic_l1 || magic == g_ej.magic_l1) ? "L1" : "L2";
   double stop = HistoryDealGetDouble(transaction.deal, DEAL_SL);
   double fill = HistoryDealGetDouble(transaction.deal, DEAL_PRICE);
   bool buy = HistoryDealGetInteger(transaction.deal, DEAL_TYPE) == DEAL_TYPE_BUY;
   int date = TokyoDate((datetime)HistoryDealGetInteger(transaction.deal, DEAL_TIME));
   LogCsv(date, sym, leg, "SERVER_SL", HistoryDealGetDouble(transaction.deal, DEAL_VOLUME),
          stop, fill, SlippageBps(buy, stop, fill), 0.0, StringFormat("deal=%I64u", transaction.deal));
}

void OnTick()  { ProcessAll(); }
void OnTimer() { ProcessAll(); }
//+------------------------------------------------------------------+
