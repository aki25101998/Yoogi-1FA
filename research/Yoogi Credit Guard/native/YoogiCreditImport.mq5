#property strict
#property description "Import two synthetic ETF quote snapshots per observed session for research replay"

#include "CreditData.mqh"

bool Spec(const string name)
{
   bool custom=false;
   if(!SymbolExist(name, custom))
   {
      if(!CustomSymbolCreate(name,"Yoogi Research\\Credit ETF")) return false;
   }
   else if(!custom)
      return false;

   if(!CustomSymbolSetString(name,SYMBOL_CURRENCY_BASE,"USD")) { Print("CREDIT_IMPORT_PROPERTY SYMBOL_CURRENCY_BASE ", GetLastError()); return false; }
   if(!CustomSymbolSetString(name,SYMBOL_CURRENCY_PROFIT,"USD")) { Print("CREDIT_IMPORT_PROPERTY SYMBOL_CURRENCY_PROFIT ", GetLastError()); return false; }
   if(!CustomSymbolSetString(name,SYMBOL_CURRENCY_MARGIN,"USD")) { Print("CREDIT_IMPORT_PROPERTY SYMBOL_CURRENCY_MARGIN ", GetLastError()); return false; }
   if(!CustomSymbolSetString(name,SYMBOL_DESCRIPTION,"Historical ETF daily proxy, synthetic bid and ask")) { Print("CREDIT_IMPORT_PROPERTY SYMBOL_DESCRIPTION ", GetLastError()); return false; }
   if(!CustomSymbolSetInteger(name,SYMBOL_DIGITS,6)) { Print("CREDIT_IMPORT_PROPERTY SYMBOL_DIGITS ", GetLastError()); return false; }
   if(!CustomSymbolSetInteger(name,SYMBOL_CHART_MODE,SYMBOL_CHART_MODE_BID)) { Print("CREDIT_IMPORT_PROPERTY SYMBOL_CHART_MODE ", GetLastError()); return false; }
   if(!CustomSymbolSetInteger(name,SYMBOL_TRADE_CALC_MODE,SYMBOL_CALC_MODE_CFDLEVERAGE)) { Print("CREDIT_IMPORT_PROPERTY SYMBOL_TRADE_CALC_MODE ", GetLastError()); return false; }
   if(!CustomSymbolSetInteger(name,SYMBOL_TRADE_MODE,SYMBOL_TRADE_MODE_FULL)) { Print("CREDIT_IMPORT_PROPERTY SYMBOL_TRADE_MODE ", GetLastError()); return false; }
   if(!CustomSymbolSetInteger(name,SYMBOL_TRADE_EXEMODE,SYMBOL_TRADE_EXECUTION_MARKET)) { Print("CREDIT_IMPORT_PROPERTY SYMBOL_TRADE_EXEMODE ", GetLastError()); return false; }
   if(!CustomSymbolSetInteger(name,SYMBOL_ORDER_MODE,SYMBOL_ORDER_MARKET)) { Print("CREDIT_IMPORT_PROPERTY SYMBOL_ORDER_MODE ", GetLastError()); return false; }
   if(!CustomSymbolSetInteger(name,SYMBOL_FILLING_MODE,SYMBOL_FILLING_FOK | SYMBOL_FILLING_IOC)) { Print("CREDIT_IMPORT_PROPERTY SYMBOL_FILLING_MODE ", GetLastError()); return false; }
   if(!CustomSymbolSetInteger(name,SYMBOL_SWAP_MODE,SYMBOL_SWAP_MODE_DISABLED)) { Print("CREDIT_IMPORT_PROPERTY SYMBOL_SWAP_MODE ", GetLastError()); return false; }
   if(!CustomSymbolSetDouble(name,SYMBOL_TRADE_TICK_SIZE,0.000001)) { Print("CREDIT_IMPORT_PROPERTY SYMBOL_TRADE_TICK_SIZE ", GetLastError()); return false; }
   if(!CustomSymbolSetDouble(name,SYMBOL_TRADE_CONTRACT_SIZE,1.0)) { Print("CREDIT_IMPORT_PROPERTY SYMBOL_TRADE_CONTRACT_SIZE ", GetLastError()); return false; }
   if(!CustomSymbolSetDouble(name,SYMBOL_VOLUME_MAX,100000.0)) { Print("CREDIT_IMPORT_PROPERTY SYMBOL_VOLUME_MAX ", GetLastError()); return false; }
   if(!CustomSymbolSetDouble(name,SYMBOL_VOLUME_MIN,1.0)) { Print("CREDIT_IMPORT_PROPERTY SYMBOL_VOLUME_MIN ", GetLastError()); return false; }
   if(!CustomSymbolSetDouble(name,SYMBOL_VOLUME_STEP,1.0)) { Print("CREDIT_IMPORT_PROPERTY SYMBOL_VOLUME_STEP ", GetLastError()); return false; }
   if(!CustomSymbolSetDouble(name,SYMBOL_VOLUME_LIMIT,100000.0)) { Print("CREDIT_IMPORT_PROPERTY SYMBOL_VOLUME_LIMIT ", GetLastError()); return false; }
   for(int i=MONDAY;i<=FRIDAY;i++)
   {
      if(!CustomSymbolSetSessionQuote(name,(ENUM_DAY_OF_WEEK)i,0,0,86399) ||
         !CustomSymbolSetSessionTrade(name,(ENUM_DAY_OF_WEEK)i,0,0,86399)) return false;
   }
   return SymbolSelect(name,true);
}

bool ImportAsset(const CreditSession &data[],const int slot)
{
   const string symbol=CreditSymbols[slot];
   ResetLastError();
   if(!Spec(symbol))
   {
      PrintFormat("CREDIT_IMPORT_SPEC_FAILED %s %d",symbol,GetLastError());
      return false;
   }
   const int asset=TradableIndices[slot];
   const int count=ArraySize(data);
   MqlTick ticks[];
   MqlRates bars[];
   if(ArrayResize(ticks,count*4) != count*4 || ArrayResize(bars,count*2) != count*2) return false;
   for(int i=0;i<count;i++)
   {
      for(int event=0;event<2;event++)
      {
         const int bar_i=i*2+event;
         const int tick_i=bar_i*2;
         const datetime timestamp=data[i].day+(event==0 ? OpenAt:CloseAt);
         const double mid=(event==0 ? data[i].open[asset]:data[i].close[asset]);
         const double bid=NormalizeDouble(mid*(1.0-ReportSlip),6);
         const double ask=NormalizeDouble(mid*(1.0+ReportSlip),6);
         for(int extra=0;extra<2;extra++)
         {
            int j=tick_i+extra;
            ticks[j].time=timestamp+extra;
            ticks[j].time_msc=(long)(timestamp+extra)*1000;
            ticks[j].bid=bid;
            ticks[j].ask=ask;
            ticks[j].flags=TICK_FLAG_BID | TICK_FLAG_ASK;
         }
         bars[bar_i].time=timestamp;
         bars[bar_i].open=bid;
         bars[bar_i].close=bid;
         bars[bar_i].high=bid;
         bars[bar_i].low=bid;
         bars[bar_i].tick_volume=2;
         bars[bar_i].spread=(int)MathRound((ask-bid)*1e6);
      }
   }
   const int n=CustomTicksReplace(symbol,(ulong)ticks[0].time_msc,(ulong)ticks[count*4-1].time_msc,ticks);
   if(n!=count*4)
   {
      PrintFormat("CREDIT_IMPORT_TICKS_FAILED %s ticks=%d expected=%d err=%d",symbol,n,count*4,GetLastError());
      return false;
   }
   const int m=CustomRatesReplace(symbol,bars[0].time,bars[count*2-1].time,bars);
   if(m!=count*2)
   {
      PrintFormat("CREDIT_IMPORT_BARS_FAILED %s bars=%d expected=%d err=%d",symbol,m,count*2,GetLastError());
      return false;
   }
   PrintFormat("CREDIT_IMPORT %s sessions=%d ticks=%d bars=%d",symbol,count,n,m);
   return true;
}

void OnStart()
{
   CreditSession sessions[];
   if(!ReadCreditSessions(sessions)) return;
   for(int i=0;i<CREDIT_TRADABLE;i++)
      if(!ImportAsset(sessions,i)) return;
   int status=FileOpen(CreditFolder+"\\import-status.txt",FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_COMMON);
   if(status==INVALID_HANDLE) return;
   FileWriteString(status,"COMPLETE "+IntegerToString(ArraySize(sessions)));
   FileClose(status);
   Print("CREDIT_IMPORT_COMPLETE");
}
