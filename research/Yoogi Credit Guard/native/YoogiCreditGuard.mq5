#property strict
#property version "1.002"
#property description "Credit guard research EA. Runs only in the MT5 Strategy Tester."
#property description "Historical daily ETF prices. Settled cash, fees and distributions tracked explicitly."

#include "CreditData.mqh"

input datetime InpFirst = D'2020.01.01';
input datetime InpLast = D'2026.12.18';
input string InpRunName = "Holdout";
input double InpFeeScale = 1.0;
input double InpDividendHaircut = 0.15;
input double InpGapInflator = 0.0;

const long CreditMagic = 6122026;
CreditSession sessions[];
double total_return[][CREDIT_ASSETS];
double credit_hy[];
double credit_ig[];
double settlement[];
int units[CREDIT_TRADABLE];
int pending[CREDIT_TRADABLE];
double ranks[CREDIT_TRADABLE];
int first_session=-1;
int last_session=-1;
int opened=-1;
int closed=-1;
int trace=INVALID_HANDLE;
int processed=0;
int orders=0;
int native_deals=0;
int risk_days=0;
int funding_limits=0;
double settled_cash=0.0;
double receivable=0.0;
double equity=0.0;
double peak=0.0;
double dd_close=0.0;
double dd_adverse=0.0;
double fees=0.0;
double withheld=0.0;
bool broken=false;

void Failure(const string message)
{
   broken=true;
   Print("CREDIT_FATAL ",message);
   TesterStop();
}

bool IsSafeRunName()
{
   const int n=StringLen(InpRunName);
   if(n<=0 || n>48) return false;
   for(int k=0;k<n;k++)
   {
      const ushort c=StringGetCharacter(InpRunName,k);
      if((c>='0'&&c<='9')||(c>='A'&&c<='Z')||(c>='a'&&c<='z')||c=='-'||c=='_') continue;
      return false;
   }
   return true;
}

bool BuildIndicators()
{
   const int n=ArraySize(sessions);
   if(ArrayResize(total_return,n)!=n || ArrayResize(credit_hy,n)!=n || ArrayResize(credit_ig,n)!=n ||
      ArrayResize(settlement,n+40)!=n+40) return false;
   ArrayInitialize(settlement,0.0);
   for(int i=0;i<n;i++)
   {
      for(int j=0;j<CREDIT_ASSETS;j++)
         total_return[i][j]=(i==0 ? 1.0 : total_return[i-1][j]*(sessions[i].close[j]+sessions[i].dividend[j])/sessions[i-1].close[j]);
      credit_hy[i]=MathLog(total_return[i][3])-.75*MathLog(total_return[i][6])-.25*MathLog(total_return[i][5]);
      credit_ig[i]=MathLog(total_return[i][4])-MathLog(total_return[i][5]);
   }
   return true;
}

bool RiskOff(const int prior)
{
   if(prior<125) return false;
   double avg_hy=0.0, avg_ig=0.0, avg_eq=0.0;
   for(int look=0;look<126;look++) avg_hy+=credit_hy[prior-look];
   for(int look=0;look<63;look++)
   {
      avg_ig+=credit_ig[prior-look];
      avg_eq+=total_return[prior-look][0];
   }
   return credit_hy[prior]<avg_hy/126.0 && credit_ig[prior]<avg_ig/63.0 && total_return[prior][0]<avg_eq/63.0;
}

int WeekIndex(const datetime day)
{
   return (int)(((long)day/86400+3)/7);
}

int SaleDelay(const datetime day)
{
   if(day>=D'2024.05.28') return 1;
   if(day>=D'2017.09.05') return 2;
   return 3;
}

void ProcessEntitlements(const int i)
{
   const double paid=settlement[i];
   settled_cash+=paid;
   receivable-=paid;
   double gross=0.0;
   for(int slot=0;slot<CREDIT_TRADABLE;slot++)
      gross+=(double)units[slot]*sessions[i].dividend[TradableIndices[slot]];
   const double retained=gross*(1.0-InpDividendHaircut);
   settlement[i+21]+=retained;
   receivable+=retained;
   withheld+=gross-retained;
}

void PlanOpen(const int i,const bool risk_off)
{
   const double rate=(risk_off ? 0.35 : 1.0);
   double target_weight[CREDIT_TRADABLE];
   target_weight[0]=rate*0.70*0.40;
   target_weight[1]=rate*0.70*0.60;
   target_weight[2]=0.30;
   target_weight[3]=1.0-(target_weight[0]+target_weight[1]+target_weight[2]);
   for(int slot=0;slot<CREDIT_TRADABLE;slot++)
   {
      const double last_close=sessions[i-1].close[TradableIndices[slot]];
      int target=(int)MathFloor(equity*.995*target_weight[slot]/last_close);
      int diff=target-units[slot];
      ranks[slot]=MathAbs(diff)*last_close;
      const bool changes_sign=(target==0)!=(units[slot]==0);
      pending[slot]=(ranks[slot]>=.02*equity || changes_sign) ? diff:0;
   }
}

bool MatchHoldings()
{
   int platform[CREDIT_TRADABLE];
   ArrayInitialize(platform,0);
   for(int i=0;i<PositionsTotal();i++)
   {
      ulong ticket=PositionGetTicket(i);
      if(ticket==0 || PositionGetInteger(POSITION_MAGIC)!=CreditMagic) return false;
      if(PositionGetInteger(POSITION_TYPE)!=POSITION_TYPE_BUY) return false;
      const string name=PositionGetString(POSITION_SYMBOL);
      bool matched=false;
      const double volume=PositionGetDouble(POSITION_VOLUME);
      for(int slot=0;slot<CREDIT_TRADABLE;slot++)
      {
         if(name!=CreditSymbols[slot]) continue;
         if(MathAbs(volume-MathRound(volume))>1e-8) return false;
         platform[slot]+=(int)MathRound(volume);
         matched=true;
         break;
      }
      if(!matched) return false;
   }
   for(int k=0;k<CREDIT_TRADABLE;k++) if(platform[k]!=units[k]) return false;
   return true;
}

bool DoDeal(const int slot,const int side,const int volume,const ulong position,const double price,double &sum)
{
   MqlTradeRequest order={};
   MqlTradeResult result={};
   order.action=TRADE_ACTION_DEAL;
   order.magic=CreditMagic;
   order.symbol=CreditSymbols[slot];
   order.position=position;
   order.volume=volume;
   order.type=(side>0 ? ORDER_TYPE_BUY : ORDER_TYPE_SELL);
   order.type_filling=ORDER_FILLING_FOK;
   order.price=price;
   order.deviation=0;
   order.comment="Credit ETF research";
   if(!OrderSend(order,result) || result.retcode!=TRADE_RETCODE_DONE || result.deal==0 ||
      MathAbs(result.volume-(double)volume)>1e-8 || result.price<=0.0 || MathAbs(result.price-price)>0.0000011)
   {
      PrintFormat("CREDIT_ORDER_MISMATCH %s volume=%d side=%d ret=%u err=%d expected=%.6f fill=%.6f comment=%s",
                  order.symbol,volume,side,result.retcode,GetLastError(),price,result.price,result.comment);
      return false;
   }
   sum+=result.price*volume;
   native_deals++;
   return true;
}

bool ExecuteSide(const int slot,const int side,const int size,const double quote,double &sum)
{
   if(side>0) return DoDeal(slot,side,size,0,quote,sum);
   int left=size;
   while(left>0)
   {
      ulong ticket=0;
      int available=0;
      for(int j=PositionsTotal()-1;j>=0;j--)
      {
         const ulong candidate=PositionGetTicket(j);
         if(candidate==0 || PositionGetString(POSITION_SYMBOL)!=CreditSymbols[slot] ||
            PositionGetInteger(POSITION_MAGIC)!=CreditMagic) continue;
         ticket=candidate;
         available=(int)MathRound(PositionGetDouble(POSITION_VOLUME));
         break;
      }
      if(ticket==0 || available<=0) return false;
      const int take=MathMin(available,left);
      if(!DoDeal(slot,side,take,ticket,quote,sum)) return false;
      left-=take;
   }
   return true;
}

bool Execute(const int i,const bool at_close)
{
   for(int side=-1;side<=1;side+=2)
   {
      bool seen[CREDIT_TRADABLE];
      ArrayInitialize(seen,false);
      for(int step=0;step<CREDIT_TRADABLE;step++)
      {
         int slot=-1;
         for(int candidate=0;candidate<CREDIT_TRADABLE;candidate++)
            if(!seen[candidate] && side*pending[candidate]>0 && (slot<0 || ranks[candidate]>ranks[slot])) slot=candidate;
         if(slot<0) break;
         seen[slot]=true;
         const int asset=TradableIndices[slot];
         const double op=sessions[i].open[asset];
         const double middle=(at_close? sessions[i].close[asset]:op);
         double jump=1.0;
         if(MathAbs(op/sessions[i-1].close[asset]-1.0)>0.015) jump+=InpGapInflator;
         const double total_slip=ReportSlip*InpFeeScale*jump;
         const double model_fill=middle*(1.0+side*total_slip);
         int quantity=MathMin(units[slot],-pending[slot]);
         if(side>0)
         {
            const int affordable=(int)MathFloor(MathMax(0.0,settled_cash-InpFeeScale)/(model_fill+.02*InpFeeScale));
            quantity=MathMin(affordable,pending[slot]);
            if(quantity<pending[slot]) funding_limits++;
         }
         if(quantity<=0) continue;
         MqlTick tick={};
         const long stamp=(long)(sessions[i].day+(at_close? CloseAt:OpenAt))*1000;
         if(!SymbolInfoTick(CreditSymbols[slot],tick) || tick.time_msc<stamp || tick.time_msc>stamp+1000)
         {
            // MT5 may load the first quote of a secondary symbol lazily even after SymbolSelect.
            // Request the current event only and keep the most recent executable bid or ask.
            MqlTick current[];
            const int ready=CopyTicksRange(CreditSymbols[slot],current,COPY_TICKS_INFO,(ulong)stamp,(ulong)(stamp+1000));
            const bool refreshed=SymbolInfoTick(CreditSymbols[slot],tick);
            if(!refreshed || tick.time_msc<stamp || tick.time_msc>stamp+1000)
            {
               PrintFormat("CREDIT_STALE_QUOTE %s time=%I64d want=%I64d range=%d",CreditSymbols[slot],tick.time_msc,stamp,ready);
               return false;
            }
         }
         const double quote=(side>0 ? tick.ask:tick.bid);
         if(MathAbs(quote-middle*(1.0+side*ReportSlip))>0.0000011)
         {
            PrintFormat("CREDIT_PROXY_MISMATCH %s %.6f %.6f",CreditSymbols[slot],quote,middle);
            return false;
         }
         double native_consideration=0.0;
         if(!ExecuteSide(slot,side,quantity,quote,native_consideration)) return false;
         const double extra_slip=(total_slip-ReportSlip)*middle*(double)quantity;
         const double commission=MathMax(1.0,.02*quantity)*InpFeeScale;
         const double cash=-side*native_consideration-commission-extra_slip;
         if(side<0)
         {
            settlement[i+SaleDelay(sessions[i].day)]+=cash;
            receivable+=cash;
         }
         else settled_cash+=cash;
         units[slot]+=side*quantity;
         pending[slot]-=side*quantity;
         orders++;
         fees+=commission+quantity*middle*total_slip;
      }
   }
   return settled_cash>=-0.0001 && MatchHoldings();
}

void MarkAdverse(const int i,const bool open_price)
{
   double value=settled_cash+receivable;
   for(int k=0;k<CREDIT_TRADABLE;k++)
   {
      const int a=TradableIndices[k];
      value+=units[k]*(open_price ? sessions[i].open[a]:sessions[i].low[a]);
   }
   dd_adverse=MathMax(dd_adverse,1.0-value/peak);
}

int OnInit()
{
   if(!MQLInfoInteger(MQL_TESTER) || _Symbol!=CreditSymbols[0] || !IsSafeRunName() ||
      InpFeeScale<1.0 || InpFeeScale>5.0 || InpDividendHaircut<0.0 || InpDividendHaircut>1.0 ||
      InpGapInflator<0.0 || InpGapInflator>5.0 || InpFirst>=InpLast)
      return INIT_PARAMETERS_INCORRECT;
   for(int k=0;k<CREDIT_TRADABLE;k++)
   {
      if(!SymbolSelect(CreditSymbols[k],true) || !SymbolInfoInteger(CreditSymbols[k],SYMBOL_CUSTOM) ||
         SymbolInfoInteger(CreditSymbols[k],SYMBOL_TRADE_CALC_MODE)!=SYMBOL_CALC_MODE_CFDLEVERAGE ||
         MathAbs(SymbolInfoDouble(CreditSymbols[k],SYMBOL_TRADE_CONTRACT_SIZE)-1.0)>1e-8 ||
         MathAbs(SymbolInfoDouble(CreditSymbols[k],SYMBOL_VOLUME_STEP)-1.0)>1e-8)
         return INIT_FAILED;
   }
   // Synchronously prime the historical stream for every symbol before the first order.
   MqlRates daily_warmup[];
   for(int k=0;k<CREDIT_TRADABLE;k++)
      if(CopyRates(CreditSymbols[k],PERIOD_H1,1,1,daily_warmup)!=1)
      {
         PrintFormat("CREDIT_WARMUP_FAILED %s %d",CreditSymbols[k],GetLastError());
         return INIT_FAILED;
      }
   if(!ReadCreditSessions(sessions) || !BuildIndicators()) return INIT_FAILED;
   const int n=ArraySize(sessions);
   for(int i=0;i<n;i++)
   {
      if(sessions[i].day<InpFirst || sessions[i].day>InpLast) continue;
      if(first_session<0) first_session=i;
      last_session=i;
   }
   if(first_session<126 || last_session<=first_session) return INIT_PARAMETERS_INCORRECT;
   const string filename=CreditFolder+"\\Credit-"+InpRunName+".csv";
   trace=FileOpen(filename,FILE_WRITE|FILE_CSV|FILE_ANSI|FILE_COMMON,',');
   if(trace==INVALID_HANDLE) return INIT_FAILED;
   FileWrite(trace,"date","equity","settled","receivable","risk_off","SPY","QQQ","GLD","SHV","orders","actual_deals","terminal_equity");
   settled_cash=AccountInfoDouble(ACCOUNT_BALANCE);
   equity=settled_cash;
   peak=equity;
   PrintFormat("CREDIT_INIT version=1.002 sessions=%d equity=%.2f",last_session-first_session+1,equity);
   return INIT_SUCCEEDED;
}

void OnTick()
{
   if(broken) return;
   const datetime now=TimeCurrent();
   const int event=(int)((long)now%86400);
   if(event!=OpenAt+1 && event!=CloseAt+1) return;
   const int i=IndexForDay(sessions,now);
   if(i<first_session || i>last_session) return;
   if(event==OpenAt+1 && opened!=i)
   {
      if(i!=first_session && closed!=i-1) { Failure("Incomplete previous session"); return; }
      ProcessEntitlements(i);
      MarkAdverse(i,true);
      const bool risk_off=RiskOff(i-1);
      if(risk_off) risk_days++;
      if(i!=last_session)
      {
         if(i==first_session || WeekIndex(sessions[i].day)!=WeekIndex(sessions[i-1].day)) PlanOpen(i,risk_off);
         if(!Execute(i,false)) { Failure("Open rebalance or holdings check failed"); return; }
      }
      opened=i;
   }
   if(event==CloseAt+1 && closed!=i)
   {
      if(opened!=i) { Failure("Open quote event was missing"); return; }
      MarkAdverse(i,false);
      if(i==last_session)
      {
         for(int k=0;k<CREDIT_TRADABLE;k++)
         {
            pending[k]=-units[k];
            ranks[k]=units[k]*sessions[i].close[TradableIndices[k]];
         }
         if(!Execute(i,true)) { Failure("Final liquidation failed"); return; }
      }
      equity=settled_cash+receivable;
      for(int k=0;k<CREDIT_TRADABLE;k++) equity+=units[k]*sessions[i].close[TradableIndices[k]];
      peak=MathMax(peak,equity);
      dd_close=MathMax(dd_close,1.0-equity/peak);
      FileWrite(trace,TimeToString(sessions[i].day,TIME_DATE),DoubleToString(equity,8),DoubleToString(settled_cash,8),
                DoubleToString(receivable,8),RiskOff(i-1)?1:0,units[0],units[1],units[2],units[3],orders,native_deals,
                DoubleToString(AccountInfoDouble(ACCOUNT_EQUITY),2));
      closed=i;
      processed++;
   }
}

double OnTester()
{
   const bool complete=(!broken && processed==last_session-first_session+1 && closed==last_session && PositionsTotal()==0);
   PrintFormat("CREDIT_RESULT valid=%d sessions=%d orders=%d native_deals=%d funding_limited=%d risk_days=%d equity=%.8f dd_close=%.8f dd_adverse=%.8f fees=%.8f dividends_withheld=%.8f",
               complete,processed,orders,native_deals,funding_limits,risk_days,equity,dd_close,dd_adverse,fees,withheld);
   return complete ? equity : -1.0;
}

void OnDeinit(const int reason)
{
   if(trace!=INVALID_HANDLE) FileClose(trace);
}
