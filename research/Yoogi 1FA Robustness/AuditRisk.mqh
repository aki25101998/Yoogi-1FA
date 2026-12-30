// Tester-only controls for comparing the original signals without Recovery.
datetime audit_dxy_ready_at = 0;

bool AuditCheckDXYHistory()
{
   if(audit_dxy_ready_at > 0) return true;
   MqlRates bars[2];
   const datetime now = TimeCurrent();
   if(CopyRates(DXY_SYMBOL, PERIOD_H1, 1, 2, bars) != 2
      || bars[1].time + PeriodSeconds(PERIOD_H1) > now
      || CopyRates(DXY_SYMBOL, PERIOD_M5, 1, 2, bars) != 2
      || bars[1].time + PeriodSeconds(PERIOD_M5) > now) return false;
   audit_dxy_ready_at = now;
   return true;
}

double AuditPairWeight(const int idx)
{
   switch(idx)
   {
      case 0: return AuditEURUSDWeight;
      case 1: return AuditAUDUSDWeight;
      case 2: return AuditUSDCADWeight;
      case 3: return AuditEURGBPWeight;
      case 4: return AuditNZDUSDWeight;
   }
   return 0.0;
}

bool AuditEntrySize(const int idx, const int direction, const MqlTick &tick,
                    double &stop, double &volume)
{
   const string sym = G_Pairs[idx].symbol;
   const double pip = G_Pairs[idx].pip_value;
   const double spread = tick.ask - tick.bid;
   const double distance = AuditStopPips * pip;
   const double price_step = SymbolInfoDouble(sym, SYMBOL_TRADE_TICK_SIZE);
   const double lot_step = SymbolInfoDouble(sym, SYMBOL_VOLUME_STEP);
   const double basis = MathMin(AccountInfoDouble(ACCOUNT_EQUITY), AccountInfoDouble(ACCOUNT_BALANCE));
   const double weight = AuditPairWeight(idx);
   if(basis <= 0 || pip <= 0 || distance <= 0 || spread < 0 || spread > MathMin(3 * pip, 0.15 * distance)
      || price_step <= 0 || lot_step <= 0 || weight <= 0 || InpRiskPercent <= 0) return false;

   double open_risk = 0;
   for(int i = PositionsTotal() - 1; i >= 0; --i)
   {
      if(PositionGetTicket(i) == 0) return false;
      const string held_sym = PositionGetString(POSITION_SYMBOL);
      const double held_stop = PositionGetDouble(POSITION_SL);
      const double held_volume = PositionGetDouble(POSITION_VOLUME);
      const bool buy = PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY;
      MqlTick held_tick;
      double cash_at_stop;
      if(held_stop <= 0 || !SymbolInfoTick(held_sym, held_tick) || held_tick.bid <= 0 || held_tick.ask <= 0
         || !OrderCalcProfit(buy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, held_sym, held_volume,
                             buy ? held_tick.bid : held_tick.ask, held_stop, cash_at_stop)) return false;
      open_risk += MathMax(0.0, -cash_at_stop);
   }
   if(PositionsTotal() >= 3) return false;

   const bool buy = direction == 1;
   const ENUM_ORDER_TYPE side = buy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
   const double entry = buy ? tick.ask : tick.bid;
   const double min_stop = SymbolInfoInteger(sym, SYMBOL_TRADE_STOPS_LEVEL) * G_Pairs[idx].point;
   const double raw_stop = buy ? MathMin(entry - distance, tick.bid - min_stop - price_step)
                               : MathMax(entry + distance, tick.ask + min_stop + price_step);
   stop = NormalizeDouble((buy ? MathFloor(raw_stop / price_step) : MathCeil(raw_stop / price_step))
                          * price_step, G_Pairs[idx].digits);
   const double budget = MathMin(basis * InpRiskPercent / 100.0 * weight,
                                 basis * 0.0075 - open_risk);
   const double stressed_exit = stop + (buy ? -2 : 2) * pip;
   double cash_per_lot;
   if(budget <= 0 || stop <= 0 || !OrderCalcProfit(side, sym, 1, entry, stressed_exit, cash_per_lot)
      || cash_per_lot >= 0) return false;
   const double cap = MathMin(-budget / cash_per_lot, SymbolInfoDouble(sym, SYMBOL_VOLUME_MAX));
   volume = NormalizeDouble(MathFloor(cap / lot_step) * lot_step, 8);
   if(volume < SymbolInfoDouble(sym, SYMBOL_VOLUME_MIN)) return false;
   double margin;
   return OrderCalcMargin(side, sym, volume, entry, margin) && margin > 0
          && AccountInfoDouble(ACCOUNT_MARGIN) + margin <= basis * 0.25
          && AccountInfoDouble(ACCOUNT_MARGIN_FREE) > margin;
}

double AuditSaveHistory()
{
   const string name = StringFormat("YG1FA-%s-%d-%d-%0.3f.csv", AuditRunTag,
                                    AuditScore, AuditStopPips, InpRiskPercent);
   int file = FileOpen(name, FILE_WRITE | FILE_CSV | FILE_COMMON | FILE_ANSI, ',');
   if(file != INVALID_HANDLE)
   {
      FileWrite(file, "time", "pair", "position", "magic", "entry", "reason", "volume", "price",
                "profit", "commission", "swap", "fee", "comment");
      if(HistorySelect(0, TimeCurrent()))
      {
         for(int i = 0; i < HistoryDealsTotal(); ++i)
         {
            const ulong deal = HistoryDealGetTicket(i);
            const long type = HistoryDealGetInteger(deal, DEAL_TYPE);
            if(deal == 0 || (type != DEAL_TYPE_BUY && type != DEAL_TYPE_SELL)) continue;
            FileWrite(file, TimeToString((datetime)HistoryDealGetInteger(deal, DEAL_TIME), TIME_DATE | TIME_SECONDS),
                      HistoryDealGetString(deal, DEAL_SYMBOL), HistoryDealGetInteger(deal, DEAL_POSITION_ID),
                      HistoryDealGetInteger(deal, DEAL_MAGIC), HistoryDealGetInteger(deal, DEAL_ENTRY),
                      HistoryDealGetInteger(deal, DEAL_REASON), HistoryDealGetDouble(deal, DEAL_VOLUME),
                      HistoryDealGetDouble(deal, DEAL_PRICE), HistoryDealGetDouble(deal, DEAL_PROFIT),
                      HistoryDealGetDouble(deal, DEAL_COMMISSION), HistoryDealGetDouble(deal, DEAL_SWAP),
                      HistoryDealGetDouble(deal, DEAL_FEE), HistoryDealGetString(deal, DEAL_COMMENT));
         }
      }
      FileWrite(file, "DATA", DXY_SYMBOL, TimeToString(audit_dxy_ready_at, TIME_DATE | TIME_SECONDS),
                Bars(DXY_SYMBOL, PERIOD_H1), Bars(DXY_SYMBOL, PERIOD_M5));
      FileWrite(file, "STATS", TesterStatistics(STAT_PROFIT), TesterStatistics(STAT_EQUITY_DDREL_PERCENT),
                TesterStatistics(STAT_PROFIT_FACTOR), TesterStatistics(STAT_TRADES),
                TesterStatistics(STAT_MIN_MARGINLEVEL));
      FileClose(file);
   }
   return TesterStatistics(STAT_PROFIT);
}
